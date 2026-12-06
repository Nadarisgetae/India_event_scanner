import fs from 'node:fs';
import path from 'node:path';
import { apiClient } from '../api/client';
import {
  getMarketDraft,
  saveMarketDraft,
  getCompanyDraft,
  saveCompanyDraft,
  getConsideredActions,
  toggleConsideredAction,
} from '../utils/storage';
import { helpContent } from '../content/helpContent';

console.log('🧪 Starting India Event Scanner Live Frontend Integration Tests...\n');

let passed = 0;
let failed = 0;

function test(name: string, fn: () => void) {
  try {
    fn();
    console.log(`✅ PASS: ${name}`);
    passed++;
  } catch (error) {
    console.error(`❌ FAIL: ${name}`);
    console.error(`   Error: ${(error as Error).message}`);
    failed++;
  }
}

function assertEqual(actual: any, expected: any, msg = '') {
  if (actual !== expected) {
    throw new Error(`${msg} Expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
  }
}

function assertTrue(cond: boolean, msg = '') {
  if (!cond) {
    throw new Error(msg || 'Expected condition to be true');
  }
}

// 1. Live API client method surface
test('apiClient exposes all live FastAPI endpoints', () => {
  const requiredMethods: Array<keyof typeof apiClient> = [
    'parseEvent',
    'fetchUrlText',
    'fetchUniverse',
    'fetchCompany',
    'fetchMacroSnapshot',
    'fetchSectors',
    'fetchSectorMatrix',
    'fetchChannels',
    'fetchCompanyProfile',
    'fetchCompanyRatios',
    'fetchReports',
    'fetchReportById',
    'deleteReport',
    'getReportPdfUrl',
    'runMarketAnalysis',
    'runCompanyAnalysis',
    'getRunStatus',
    'cancelRun',
    'fetchKeyStats',
    'addKey',
    'deleteKey',
    'testKey',
    'fetchModels',
    'fetchDataStatus',
    'refreshDataSource',
    'connectRunStream',
  ];
  for (const m of requiredMethods) {
    assertTrue(typeof apiClient[m] === 'function', `Missing apiClient method: ${String(m)}`);
  }
});

test('getReportPdfUrl builds valid backend PDF route', () => {
  const url = apiClient.getReportPdfUrl('MR-123456');
  assertTrue(url.endsWith('/api/v1/reports/MR-123456/pdf'), `Unexpected URL: ${url}`);
});

// 2. Clean Draft & Local Storage Persistence
test('Market & Company run drafts persist without mock keys', () => {
  saveMarketDraft({
    eventText: 'SEBI hikes STT on equity options and derivatives',
    depth: 'standard',
    parseSource: 'deterministic_kb',
    activeRunId: 'run-test-123',
  });
  const mDraft = getMarketDraft();
  assertEqual(mDraft?.eventText, 'SEBI hikes STT on equity options and derivatives');
  assertEqual(mDraft?.depth, 'standard');
  assertEqual(mDraft?.activeRunId, 'run-test-123');

  saveCompanyDraft({
    symbol: 'SUNPHARMA',
    eventText: 'USFDA issues Form 483 observations for Halol plant',
    depth: 'deep',
  });
  const cDraft = getCompanyDraft();
  assertEqual(cDraft?.symbol, 'SUNPHARMA');
  assertEqual(cDraft?.depth, 'deep');
});

test('Action item considered checkboxes toggle cleanly', () => {
  const reportId = 'CR-LIVE-TEST';
  const before = getConsideredActions(reportId);
  assertTrue(!before['imm_0']);
  const after1 = toggleConsideredAction(reportId, 'imm_0');
  assertEqual(after1['imm_0'], true);
  const after2 = toggleConsideredAction(reportId, 'imm_0');
  assertTrue(!after2['imm_0'], 'Expected toggled-off key to be removed');
});

// 3. Help Content & SEBI Disclaimer integrity
test('Help documentation contains SEBI disclaimer and zero mock mode claims', () => {
  assertTrue(helpContent.disclaimer.content.includes('SEBI'), 'Disclaimer missing SEBI notice');
  assertTrue(!helpContent.disclaimer.content.toLowerCase().includes('demonstration prototype (mock ui)'));
  assertTrue(helpContent.faq.questions.length >= 4);
});

// 4. Zero Demo/Mock Mode Guards across codebase
test('Legacy mock/demo files have been completely deleted', () => {
  const srcRoot = path.resolve(import.meta.dirname || __dirname, '..');
  const forbiddenPaths = [
    'api/mockApi.ts',
    'components/DemoBanner.tsx',
    'utils/demoSettings.ts',
    'simulator/runSimulator.ts',
    'data/scenarios',
    'data/templateVariants.json',
    'data/keys.json',
    'data/models.json',
    'data/dataStatus.json',
    'data/reportsHistory.json',
  ];
  for (const rel of forbiddenPaths) {
    assertTrue(!fs.existsSync(path.join(srcRoot, rel)), `Legacy mock file still exists: ${rel}`);
  }
});

test('Zero production source files reference mockApi, DemoBanner, demoSettings, MA-G, or hardcoded presets', () => {
  const srcRoot = path.resolve(import.meta.dirname || __dirname, '..');
  const forbiddenTokens = [
    'mockApi',
    'DemoBanner',
    'demoSettings',
    'runSimulator',
    'DEMO — SAMPLE DATA',
    'Generic Fallback',
    'QUICK_EXAMPLES',
    'BENCHMARK_EVENTS',
    'SAMPLE_CSV',
    'SAMPLE_EVENTS',
    'exampleEvents',
    'MA-G',
    '[Radar Chart Placeholder',
    'sample/demo content',
    'PortfolioStress',
    'ExchangeFilings',
    'parsePortfolioCSV',
    'analyzePortfolio',
    'fetchFilings',
    '/portfolio',
    '/filings',
  ];

  function walk(dir: string): string[] {
    const out: string[] = [];
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        out.push(...walk(full));
      } else if (entry.name.endsWith('.ts') || entry.name.endsWith('.tsx')) {
        if (!full.endsWith('runTests.ts')) out.push(full);
      }
    }
    return out;
  }

  for (const file of walk(srcRoot)) {
    const content = fs.readFileSync(file, 'utf-8');
    for (const tok of forbiddenTokens) {
      assertTrue(!content.includes(tok), `Forbidden token "${tok}" found in ${path.relative(srcRoot, file)}`);
    }
  }
});

test('Mode A & Mode B run monitors align with backend step IDs (A1..A10, B1..B8)', () => {
  const srcRoot = path.resolve(import.meta.dirname || __dirname, '..');
  const marketRun = fs.readFileSync(path.join(srcRoot, 'pages/MarketRun.tsx'), 'utf-8');
  for (let i = 1; i <= 10; i++) {
    assertTrue(marketRun.includes(`'A${i}'`), `MarketRun.tsx missing step A${i}`);
  }
  const companyRun = fs.readFileSync(path.join(srcRoot, 'pages/CompanyRun.tsx'), 'utf-8');
  for (let i = 1; i <= 8; i++) {
    assertTrue(companyRun.includes(`'B${i}'`), `CompanyRun.tsx missing step B${i}`);
  }
});

test('MarketReport hides removed cards and uses plain-English labels', () => {
  const srcRoot = path.resolve(import.meta.dirname || __dirname, '..');
  const marketReport = fs.readFileSync(path.join(srcRoot, 'pages/MarketReport.tsx'), 'utf-8');
  assertTrue(!marketReport.includes('id="macro-impact"'), 'MarketReport.tsx must not render Macro Impact card');
  assertTrue(!marketReport.includes('id="scenarios"'), 'MarketReport.tsx must not render Scenarios card');
  assertTrue(!marketReport.includes('id="assumptions"'), 'MarketReport.tsx must not render Assumptions & Limitations card');
  assertTrue(!marketReport.includes('Macro Backdrop'), 'MarketReport.tsx should use plain-English market snapshot title');
  assertTrue(!marketReport.includes('Historical Analogues'), 'MarketReport.tsx should use plain-English past news title');
  assertTrue(marketReport.includes('Quick Summary'), 'MarketReport.tsx should use Quick Summary');
  assertTrue(marketReport.includes('Direct Impact (1st-Order)'), 'MarketReport.tsx should render 1st/2nd/3rd-order hierarchy');
  assertTrue(marketReport.includes('CaseStudyStoryCard'), 'MarketReport.tsx should render CaseStudyStoryCard');
  assertTrue(marketReport.includes('How Impact Plays Out Over Time'), 'MarketReport.tsx should keep Timeline card');
  assertTrue(marketReport.includes('What to Watch Next'), 'MarketReport.tsx should keep Watch-list card');
  const companyReport = fs.readFileSync(path.join(srcRoot, 'pages/CompanyReport.tsx'), 'utf-8');
  assertTrue(companyReport.includes('CaseStudyStoryCard'), 'CompanyReport.tsx should render CaseStudyStoryCard');
});

console.log(`\n========================================`);
console.log(`Test Summary: ${passed} passed, ${failed} failed`);
console.log(`========================================`);

if (failed > 0) {
  process.exit(1);
}

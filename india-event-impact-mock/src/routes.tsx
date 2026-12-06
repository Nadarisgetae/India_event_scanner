import { createHashRouter } from 'react-router-dom';
import { Layout } from '@/components/Layout';
import { Home } from '@/pages/Home';
import { MarketInput } from '@/pages/MarketInput';
import { MarketConfirm } from '@/pages/MarketConfirm';
import { MarketRun } from '@/pages/MarketRun';
import { MarketReport } from '@/pages/MarketReport';
import { CompanyInput } from '@/pages/CompanyInput';
import { CompanyConfirm } from '@/pages/CompanyConfirm';
import { CompanyRun } from '@/pages/CompanyRun';
import { CompanyReport } from '@/pages/CompanyReport';
import { ReportsHistory } from '@/pages/ReportsHistory';
import { Settings } from '@/pages/Settings';
import { DataStatus } from '@/pages/DataStatus';
import { Help } from '@/pages/Help';
import { StyleGuide } from '@/pages/StyleGuide';
import { NotFound } from '@/pages/NotFound';

export const router = createHashRouter([
  {
    path: '/',
    element: <Layout />,
    children: [
      { index: true, element: <Home /> },
      { path: 'market', element: <MarketInput /> },
      { path: 'market/confirm', element: <MarketConfirm /> },
      { path: 'market/run', element: <MarketRun /> },
      { path: 'market/run/:runId', element: <MarketRun /> },
      { path: 'market/report/:id', element: <MarketReport /> },
      { path: 'company', element: <CompanyInput /> },
      { path: 'company/confirm', element: <CompanyConfirm /> },
      { path: 'company/run', element: <CompanyRun /> },
      { path: 'company/run/:runId', element: <CompanyRun /> },
      { path: 'company/report/:id', element: <CompanyReport /> },
      { path: 'reports', element: <ReportsHistory /> },
      { path: 'history', element: <ReportsHistory /> },
      { path: 'settings', element: <Settings /> },
      { path: 'data-status', element: <DataStatus /> },
      { path: 'help', element: <Help /> },
      { path: 'styleguide', element: <StyleGuide /> },
      { path: '*', element: <NotFound /> },
    ],
  },
]);
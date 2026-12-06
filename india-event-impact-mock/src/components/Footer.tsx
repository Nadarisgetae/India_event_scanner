import { ExternalLink, Info, ShieldCheck } from 'lucide-react';
import { Link } from 'react-router-dom';

export function Footer() {
  return (
    <footer className="no-print border-t border-border bg-surface/50 mt-auto" role="contentinfo">
      <div className="max-w-[1400px] mx-auto px-4 py-4">
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3 text-sm text-text-muted">
          <div className="flex items-center gap-3 flex-wrap">
            <span>India Event Scanner v2.4.0</span>
            <span className="text-border mx-1" aria-hidden="true">|</span>
            <Link
              to="/help"
              className="hover:text-text transition-colors flex items-center gap-1"
            >
              <Info className="h-3.5 w-3.5" aria-hidden="true" />
              Help & SEBI Disclaimer
            </Link>
            <span className="text-border mx-1" aria-hidden="true">|</span>
            <a
              href="https://github.com/Nadarisgetae/India_event_scanner"
              target="_blank"
              rel="noopener noreferrer"
              className="hover:text-text transition-colors flex items-center gap-1"
            >
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              Source
            </a>
          </div>
          <div className="flex items-center gap-1.5 text-xs">
            <ShieldCheck className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
            <span>Quantitative & Educational Research Intelligence Only — Not SEBI Investment Advice.</span>
          </div>
        </div>
      </div>
    </footer>
  );
}

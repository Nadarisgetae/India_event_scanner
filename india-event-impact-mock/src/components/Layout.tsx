import { Outlet, useLocation } from 'react-router-dom';
import { TopBar } from './TopBar';
import { MacroTicker } from './MacroTicker';
import { MobileTabBar } from './MobileTabBar';
import { Footer } from './Footer';

export function Layout() {
  const location = useLocation();

  return (
    <div className="flex flex-col min-h-screen bg-bg pb-16 md:pb-0">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-3 focus:py-2 focus:bg-brand focus:text-white focus:rounded-md"
      >
        Skip to content
      </a>

      {/* Top Bar */}
      <TopBar />

      {/* Macro Ticker Strip */}
      <MacroTicker />

      {/* Main Content */}
      <main id="main-content" className="flex-1 w-full max-w-[1400px] mx-auto px-4 py-6">
        <Outlet />
      </main>

      {/* Footer */}
      <Footer />

      {/* Mobile Tab Bar */}
      <MobileTabBar currentPath={location.pathname} />
    </div>
  );
}
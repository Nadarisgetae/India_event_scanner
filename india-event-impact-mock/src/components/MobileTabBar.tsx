import { NavLink } from 'react-router-dom';
import { LayoutDashboard, TrendingUp, Building2, FileText, MoreHorizontal } from 'lucide-react';

const mainTabs = [
  { path: '/', label: 'Home', icon: LayoutDashboard },
  { path: '/market', label: 'Market', icon: TrendingUp },
  { path: '/company', label: 'Company', icon: Building2 },
  { path: '/reports', label: 'Reports', icon: FileText },
];

const morePaths = ['/knowledge', '/settings', '/help'];

interface MobileTabBarProps {
  currentPath: string;
}

export function MobileTabBar({ currentPath }: MobileTabBarProps) {
  const isMoreActive = morePaths.some((p) => currentPath.startsWith(p));

  return (
    <nav
      className="no-print fixed bottom-0 left-0 right-0 z-40 md:hidden bg-surface border-t border-border"
      role="navigation"
      aria-label="Mobile bottom navigation"
    >
      <div className="grid grid-cols-5">
        {mainTabs.map(({ path, label, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === '/'}
            className={({ isActive }) =>
              `flex flex-col items-center gap-1 px-2 py-2.5 transition-colors ${
                isActive
                  ? 'text-brand'
                  : 'text-text-muted active:text-text'
              }`
            }
            aria-current={(path === '/' ? currentPath === '/' : currentPath.startsWith(path)) ? 'page' : undefined}
          >
            <Icon className="h-5 w-5" aria-hidden="true" />
            <span className="text-xs font-medium">{label}</span>
          </NavLink>
        ))}
        <NavLink
          to="/knowledge/sectors"
          className={`flex flex-col items-center gap-1 px-2 py-2.5 transition-colors ${
            isMoreActive ? 'text-brand' : 'text-text-muted active:text-text'
          }`}
          aria-current={isMoreActive ? 'page' : undefined}
        >
          <MoreHorizontal className="h-5 w-5" aria-hidden="true" />
          <span className="text-xs font-medium">More</span>
        </NavLink>
      </div>
    </nav>
  );
}
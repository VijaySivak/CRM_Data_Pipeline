'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  Upload, GitBranch, Play, BarChart3, AlertTriangle, ScrollText, Database,
} from 'lucide-react';

const navItems = [
  { href: '/', label: 'Upload', icon: Upload, color: 'text-accent-blue' },
  { href: '/mapping', label: 'Mapping', icon: GitBranch, color: 'text-accent-purple' },
  { href: '/pipeline', label: 'Pipeline', icon: Play, color: 'text-accent-cyan' },
  { href: '/results', label: 'Results', icon: BarChart3, color: 'text-accent-green' },
  { href: '/exceptions', label: 'Exceptions', icon: AlertTriangle, color: 'text-accent-amber' },
  { href: '/audit', label: 'Audit Log', icon: ScrollText, color: 'text-accent-rose' },
];

export default function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="fixed left-0 top-0 h-full w-64 bg-dark-950 border-r border-dark-700 flex flex-col z-50">
      {/* Logo */}
      <div className="p-6 border-b border-dark-700">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-accent-blue to-accent-purple flex items-center justify-center shadow-glow-blue">
            <Database className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="text-sm font-bold gradient-text">CRM ETL</h1>
            <p className="text-[10px] text-dark-400 tracking-wider uppercase">Salesforce Migration</p>
          </div>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 p-4 space-y-1">
        {navItems.map((item) => {
          const isActive = pathname === item.href;
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`
                flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium
                transition-all duration-200 group relative
                ${isActive
                  ? 'bg-dark-800 text-white shadow-lg'
                  : 'text-dark-400 hover:text-white hover:bg-dark-800/50'
                }
              `}
            >
              {isActive && (
                <div className="absolute left-0 top-1/2 -translate-y-1/2 w-1 h-8 rounded-r-full bg-gradient-to-b from-accent-blue to-accent-purple" />
              )}
              <Icon className={`w-4 h-4 ${isActive ? item.color : 'group-hover:' + item.color}`} />
              {item.label}
            </Link>
          );
        })}
      </nav>

      {/* Footer */}
      <div className="p-4 border-t border-dark-700">
        <div className="glass-card p-3 text-center">
          <p className="text-[10px] text-dark-400 uppercase tracking-widest">v1.0</p>
          <p className="text-xs text-dark-300 mt-1">Enterprise Demo</p>
        </div>
      </div>
    </aside>
  );
}

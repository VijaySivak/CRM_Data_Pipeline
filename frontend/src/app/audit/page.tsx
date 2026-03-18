'use client';

import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { ScrollText, Loader2, Clock, CheckCircle2, AlertCircle, Cpu, Database, Code, Shield } from 'lucide-react';
import { getAuditLog } from '@/lib/api';

interface AuditEntry {
  timestamp: number;
  iso_time: string;
  stage: string;
  action: string;
  status: string;
  details: any;
}

const stageIcons: Record<string, any> = {
  upload: Database,
  classification: Cpu,
  classification_agent: Cpu,
  profiling: Database,
  mapping: Code,
  mapping_agent: Code,
  transformation_agent: Code,
  guardrails: Shield,
  sandbox: Shield,
  etl: Database,
  data_quality: CheckCircle2,
  verification: CheckCircle2,
  resolution: CheckCircle2,
  ai: Cpu,
};

const stageColors: Record<string, string> = {
  upload: 'text-accent-blue',
  classification: 'text-accent-purple',
  classification_agent: 'text-accent-purple',
  profiling: 'text-accent-cyan',
  mapping: 'text-accent-blue',
  mapping_agent: 'text-accent-blue',
  transformation_agent: 'text-accent-amber',
  guardrails: 'text-accent-green',
  sandbox: 'text-accent-green',
  etl: 'text-accent-cyan',
  data_quality: 'text-accent-green',
  verification: 'text-accent-green',
  resolution: 'text-accent-amber',
  ai: 'text-accent-purple',
};

export default function AuditPage() {
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [expandedIdx, setExpandedIdx] = useState<number | null>(null);
  const [filter, setFilter] = useState<string>('all');

  useEffect(() => {
    loadAudit();
  }, []);

  async function loadAudit() {
    try {
      const data = await getAuditLog();
      setEntries(data.audit_log || []);
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  }

  const stages = ['all', ...Array.from(new Set(entries.map((e) => e.stage)))];
  const filtered = filter === 'all' ? entries : entries.filter((e) => e.stage === filter);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-96">
        <Loader2 className="w-8 h-8 animate-spin text-accent-blue" />
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto space-y-8">
      <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }} className="space-y-2">
        <h1 className="text-3xl font-bold gradient-text">Audit Log</h1>
        <p className="text-dark-400 text-sm">Complete timeline of AI decisions and pipeline actions</p>
      </motion.div>

      {/* Stage Filter */}
      <div className="flex gap-2 flex-wrap">
        {stages.map((stage) => (
          <button
            key={stage}
            onClick={() => setFilter(stage)}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
              filter === stage
                ? 'bg-accent-blue/20 text-accent-blue border border-accent-blue/30'
                : 'bg-dark-800 text-dark-400 border border-dark-700 hover:text-white'
            }`}
          >
            {stage}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <div className="float-card p-12 text-center">
          <ScrollText className="w-12 h-12 text-dark-500 mx-auto mb-4" />
          <p className="text-dark-400">No audit entries yet</p>
        </div>
      ) : (
        <div className="space-y-2">
          {filtered.map((entry, i) => {
            const Icon = stageIcons[entry.stage] || Clock;
            const colorClass = stageColors[entry.stage] || 'text-dark-400';
            const isExpanded = expandedIdx === i;

            return (
              <motion.div
                key={i}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: i * 0.02 }}
                className="glass-card overflow-hidden cursor-pointer"
                onClick={() => setExpandedIdx(isExpanded ? null : i)}
              >
                <div className="p-4 flex items-center gap-4">
                  <Icon className={`w-4 h-4 flex-shrink-0 ${colorClass}`} />
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-3">
                      <span className={`text-xs font-semibold uppercase tracking-wider ${colorClass}`}>
                        {entry.stage}
                      </span>
                      <span className="text-sm text-white">{entry.action}</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    {entry.status === 'error' ? (
                      <AlertCircle className="w-3.5 h-3.5 text-accent-rose" />
                    ) : (
                      <CheckCircle2 className="w-3.5 h-3.5 text-accent-green" />
                    )}
                    <span className="text-xs text-dark-500 tabular-nums">{entry.iso_time}</span>
                  </div>
                </div>

                {isExpanded && entry.details && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    className="px-4 pb-4 border-t border-dark-700"
                  >
                    <pre className="text-xs text-dark-300 mt-3 p-3 bg-dark-900/50 rounded-lg overflow-auto max-h-48">
                      {JSON.stringify(entry.details, null, 2)}
                    </pre>
                  </motion.div>
                )}
              </motion.div>
            );
          })}
        </div>
      )}
    </div>
  );
}

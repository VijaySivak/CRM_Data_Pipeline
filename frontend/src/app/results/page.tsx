'use client';

import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import {
  BarChart3, Download, FileText, CheckCircle2, AlertTriangle,
  Loader2, Eye, EyeOff, Database,
} from 'lucide-react';
import { getResults, downloadFile } from '@/lib/api';

export default function ResultsPage() {
  const [results, setResults] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [maskPII, setMaskPII] = useState(true);
  const [activeTab, setActiveTab] = useState<string>('');

  useEffect(() => {
    loadResults();
  }, []);

  async function loadResults() {
    try {
      const data = await getResults();
      setResults(data);
      const firstObj = Object.keys(data.previews || {})[0];
      if (firstObj) setActiveTab(firstObj);
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  }

  function maskValue(val: string, col: string): string {
    if (!maskPII) return val;
    if (!val) return val;
    const colLower = col.toLowerCase();
    if (colLower.includes('email')) {
      const parts = val.split('@');
      if (parts.length === 2) return parts[0][0] + '***@' + parts[1];
    }
    if (colLower.includes('phone')) {
      return val.slice(0, 3) + '***' + val.slice(-2);
    }
    return val;
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-96">
        <Loader2 className="w-8 h-8 animate-spin text-accent-blue" />
      </div>
    );
  }

  if (!results || !results.previews || Object.keys(results.previews).length === 0) {
    return (
      <div className="max-w-4xl mx-auto">
        <h1 className="text-3xl font-bold gradient-text mb-4">Results Dashboard</h1>
        <div className="float-card p-12 text-center">
          <Database className="w-12 h-12 text-dark-500 mx-auto mb-4" />
          <p className="text-dark-400">No results yet. Run the pipeline first.</p>
          <a href="/pipeline" className="inline-block mt-4 text-accent-blue text-sm hover:underline">Go to Pipeline →</a>
        </div>
      </div>
    );
  }

  const validation = results.validation || {};
  const dq = validation.data_quality || {};
  const ver = validation.verification || {};

  return (
    <div className="max-w-6xl mx-auto space-y-8">
      <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }} className="flex items-center justify-between">
        <div className="space-y-2">
          <h1 className="text-3xl font-bold gradient-text">Results Dashboard</h1>
          <p className="text-dark-400 text-sm">Salesforce-ready datasets and validation reports</p>
        </div>
        <button
          onClick={() => setMaskPII(!maskPII)}
          className="flex items-center gap-2 px-4 py-2 rounded-xl bg-dark-800 border border-dark-600 text-sm text-dark-300 hover:text-white transition-all"
        >
          {maskPII ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
          {maskPII ? 'PII Masked' : 'PII Visible'}
        </button>
      </motion.div>

      {/* KPI Cards */}
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.1 }} className="grid grid-cols-4 gap-4">
        {[
          { label: 'Total Records', value: ver.summary?.output_total_rows || 0, color: '#3b82f6' },
          { label: 'Objects Generated', value: Object.keys(results.previews).length, color: '#8b5cf6' },
          { label: 'DQ Status', value: (dq.overall_status || 'N/A').toUpperCase(), color: dq.overall_status === 'pass' ? '#10b981' : '#f59e0b' },
          { label: 'Issues Found', value: dq.total_issues || 0, color: dq.total_issues > 0 ? '#f59e0b' : '#10b981' },
        ].map((kpi, i) => (
          <motion.div
            key={kpi.label}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 + i * 0.05 }}
            className="kpi-card"
            style={{ '--kpi-color': kpi.color } as any}
          >
            <p className="text-xs text-dark-400 uppercase tracking-wider">{kpi.label}</p>
            <p className="text-2xl font-bold text-white mt-2">{kpi.value}</p>
          </motion.div>
        ))}
      </motion.div>

      {/* Object Tabs */}
      <div className="flex gap-2 border-b border-dark-700 pb-0">
        {Object.keys(results.previews).map((obj) => (
          <button
            key={obj}
            onClick={() => setActiveTab(obj)}
            className={`px-4 py-2.5 text-sm font-medium rounded-t-lg transition-all ${
              activeTab === obj
                ? 'bg-dark-800 text-white border border-dark-600 border-b-dark-800 -mb-px'
                : 'text-dark-400 hover:text-white'
            }`}
          >
            {obj} ({results.previews[obj].rows})
          </button>
        ))}
      </div>

      {/* Active Table Preview */}
      {activeTab && results.previews[activeTab] && (
        <motion.div key={activeTab} initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="float-card overflow-hidden">
          <div className="px-6 py-4 border-b border-dark-700 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <span className="font-medium text-white">sf_{activeTab.toLowerCase()}s.csv</span>
              <span className="text-xs text-dark-400">{results.previews[activeTab].rows} rows &bull; {results.previews[activeTab].columns.length} columns</span>
            </div>
            <button
              onClick={() => downloadFile(`sf_${activeTab.toLowerCase()}s.csv`)}
              className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-accent-blue/10 border border-accent-blue/20 text-accent-blue text-xs hover:bg-accent-blue/20 transition-all"
            >
              <Download className="w-3 h-3" /> Download
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  {results.previews[activeTab].columns.map((col: string) => (
                    <th key={col}>{col}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {(results.previews[activeTab].preview || []).map((row: any, i: number) => (
                  <tr key={i}>
                    {results.previews[activeTab].columns.map((col: string) => (
                      <td key={col} className="text-dark-200">
                        {maskValue(String(row[col] ?? ''), col)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </motion.div>
      )}

      {/* Download All Outputs */}
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.3 }} className="float-card p-6">
        <h3 className="text-sm font-semibold text-dark-300 uppercase tracking-wider mb-4">All Output Artifacts</h3>
        <div className="grid grid-cols-2 gap-3">
          {Object.entries(results.outputs || {}).map(([name, info]: [string, any]) => (
            <button
              key={name}
              onClick={() => downloadFile(name)}
              className="flex items-center gap-3 p-3 rounded-xl bg-dark-800/50 border border-dark-700 hover:border-accent-blue/30 transition-all text-left group"
            >
              <FileText className="w-4 h-4 text-dark-400 group-hover:text-accent-blue transition-colors" />
              <div className="flex-1 min-w-0">
                <p className="text-sm text-white truncate">{name}</p>
                <p className="text-xs text-dark-500">{(info.size_bytes / 1024).toFixed(1)} KB</p>
              </div>
              <Download className="w-3 h-3 text-dark-500 group-hover:text-accent-blue transition-colors" />
            </button>
          ))}
        </div>
      </motion.div>

      {/* Verification Summary */}
      {ver.issues && ver.issues.length > 0 && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="float-card p-6">
          <h3 className="text-sm font-semibold text-dark-300 uppercase tracking-wider mb-4">Verification Issues</h3>
          <div className="space-y-2">
            {ver.issues.map((issue: any, i: number) => (
              <div key={i} className={`flex items-start gap-3 p-3 rounded-lg ${
                issue.severity === 'error' ? 'bg-accent-rose/10' : 'bg-accent-amber/10'
              }`}>
                {issue.severity === 'error'
                  ? <AlertTriangle className="w-4 h-4 text-accent-rose flex-shrink-0 mt-0.5" />
                  : <AlertTriangle className="w-4 h-4 text-accent-amber flex-shrink-0 mt-0.5" />
                }
                <div>
                  <span className="text-xs font-medium text-dark-300">{issue.object}</span>
                  <p className="text-sm text-dark-200">{issue.message}</p>
                </div>
              </div>
            ))}
          </div>
        </motion.div>
      )}
    </div>
  );
}

'use client';

import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { AlertTriangle, CheckCircle, XCircle, Loader2, Edit3 } from 'lucide-react';
import { getResults, resolveExceptions } from '@/lib/api';

interface ExceptionItem {
  object?: string;
  file?: string;
  error: string;
  type: string;
  resolution?: string;
  fix?: string;
}

export default function ExceptionsPage() {
  const [exceptions, setExceptions] = useState<ExceptionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [resolving, setResolving] = useState<number | null>(null);

  useEffect(() => {
    loadExceptions();
  }, []);

  async function loadExceptions() {
    try {
      const data = await getResults();
      setExceptions(data.exceptions || []);
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  }

  async function handleResolve(index: number, action: string) {
    setResolving(index);
    try {
      await resolveExceptions([{ index, action }]);
      setExceptions((prev) => prev.filter((_, i) => i !== index));
    } catch (e) {
      console.error(e);
    }
    setResolving(null);
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-96">
        <Loader2 className="w-8 h-8 animate-spin text-accent-blue" />
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }} className="space-y-2">
        <h1 className="text-3xl font-bold gradient-text">Exception Review</h1>
        <p className="text-dark-400 text-sm">Review and resolve flagged records and transformation errors</p>
      </motion.div>

      {exceptions.length === 0 ? (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="float-card p-12 text-center">
          <CheckCircle className="w-12 h-12 text-accent-green mx-auto mb-4" />
          <p className="text-white font-medium">No exceptions found</p>
          <p className="text-dark-400 text-sm mt-2">All records processed successfully</p>
        </motion.div>
      ) : (
        <div className="space-y-4">
          <div className="glass-card p-4 flex items-center gap-3">
            <AlertTriangle className="w-5 h-5 text-accent-amber" />
            <span className="text-sm text-dark-300">
              <span className="text-white font-bold">{exceptions.length}</span> exception(s) require review
            </span>
          </div>

          {exceptions.map((exc, i) => (
            <motion.div
              key={i}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.05 }}
              className="float-card p-5"
            >
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center gap-3 mb-2">
                    <span className="px-2 py-0.5 rounded text-xs font-semibold bg-accent-amber/10 text-accent-amber border border-accent-amber/20">
                      {exc.type}
                    </span>
                    {exc.object && (
                      <span className="text-xs text-dark-400">Object: <span className="text-white">{exc.object}</span></span>
                    )}
                    {exc.file && (
                      <span className="text-xs text-dark-400">File: <span className="text-white">{exc.file}</span></span>
                    )}
                  </div>
                  <p className="text-sm text-dark-200 mt-1">{exc.error}</p>
                </div>
                <div className="flex items-center gap-2 ml-4">
                  <button
                    onClick={() => handleResolve(i, 'approve')}
                    disabled={resolving === i}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-accent-green/10 border border-accent-green/20 text-accent-green text-xs hover:bg-accent-green/20 transition-all disabled:opacity-50"
                  >
                    {resolving === i ? <Loader2 className="w-3 h-3 animate-spin" /> : <CheckCircle className="w-3 h-3" />}
                    Approve
                  </button>
                  <button
                    onClick={() => handleResolve(i, 'reject')}
                    disabled={resolving === i}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-accent-rose/10 border border-accent-rose/20 text-accent-rose text-xs hover:bg-accent-rose/20 transition-all disabled:opacity-50"
                  >
                    <XCircle className="w-3 h-3" /> Reject
                  </button>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      )}
    </div>
  );
}

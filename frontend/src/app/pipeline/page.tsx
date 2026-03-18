'use client';

import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import {
  Play, Upload, Search, GitBranch, Code, Zap, CheckCircle2,
  Loader2, AlertCircle, Shield, ArrowRight,
} from 'lucide-react';
import { getPipelineState, generateMapping, generateCode, executeTransform } from '@/lib/api';

interface StepInfo {
  id: string;
  label: string;
  icon: any;
  color: string;
  description: string;
}

const STEPS: StepInfo[] = [
  { id: 'upload', label: 'Upload', icon: Upload, color: '#3b82f6', description: 'Files uploaded & classified' },
  { id: 'profile', label: 'Profile', icon: Search, color: '#8b5cf6', description: 'Data profiled & analyzed' },
  { id: 'map', label: 'Map', icon: GitBranch, color: '#06b6d4', description: 'Schema mappings generated' },
  { id: 'codegen', label: 'Code Gen', icon: Code, color: '#f59e0b', description: 'Transformation code created' },
  { id: 'validate', label: 'Validate', icon: Shield, color: '#10b981', description: 'Code safety verified' },
  { id: 'execute', label: 'Execute', icon: Zap, color: '#f43f5e', description: 'ETL transformations run' },
];

type StepStatus = 'pending' | 'active' | 'done' | 'error';

export default function PipelinePage() {
  const [stepStatuses, setStepStatuses] = useState<Record<string, StepStatus>>({});
  const [activeStep, setActiveStep] = useState<string | null>(null);
  const [codePreview, setCodePreview] = useState<string>('');
  const [codeConfidence, setCodeConfidence] = useState<number>(0);
  const [codeSafe, setCodeSafe] = useState<boolean | null>(null);
  const [executionResult, setExecutionResult] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    checkState();
  }, []);

  async function checkState() {
    try {
      const state = await getPipelineState();
      const statuses: Record<string, StepStatus> = {};
      if (Object.keys(state.files || {}).length > 0) statuses['upload'] = 'done';
      if (state.profiles) statuses['profile'] = 'done';
      if (state.mapping_spec) statuses['map'] = 'done';
      if (state.has_code) {
        statuses['codegen'] = 'done';
        statuses['validate'] = 'done';
      }
      if (state.executed) statuses['execute'] = 'done';
      setStepStatuses(statuses);
    } catch (e) {
      console.error(e);
    }
  }

  async function runFullPipeline() {
    setRunning(true);
    setError(null);
    setExecutionResult(null);

    try {
      // Step: Map
      if (stepStatuses['map'] !== 'done') {
        setActiveStep('map');
        setStepStatuses((s) => ({ ...s, map: 'active' }));
        await generateMapping();
        setStepStatuses((s) => ({ ...s, map: 'done' }));
      }

      // Step: Code Gen
      setActiveStep('codegen');
      setStepStatuses((s) => ({ ...s, codegen: 'active' }));
      const codeResult = await generateCode();
      setCodePreview(codeResult.code || '');
      setCodeConfidence(codeResult.confidence || 0);
      setCodeSafe(codeResult.safe);
      setStepStatuses((s) => ({ ...s, codegen: 'done' }));

      // Step: Validate
      setActiveStep('validate');
      setStepStatuses((s) => ({ ...s, validate: 'active' }));
      await new Promise((r) => setTimeout(r, 500));
      if (!codeResult.safe) {
        setStepStatuses((s) => ({ ...s, validate: 'error' }));
        setError(`Code safety check failed: ${(codeResult.guardrail_issues || []).join(', ')}`);
        setRunning(false);
        return;
      }
      setStepStatuses((s) => ({ ...s, validate: 'done' }));

      // Step: Execute
      setActiveStep('execute');
      setStepStatuses((s) => ({ ...s, execute: 'active' }));
      const execResult = await executeTransform();
      setExecutionResult(execResult);
      setStepStatuses((s) => ({ ...s, execute: 'done' }));
      setActiveStep(null);
    } catch (e: any) {
      setError(e.message);
      if (activeStep) {
        setStepStatuses((s) => ({ ...s, [activeStep as string]: 'error' }));
      }
    }
    setRunning(false);
  }

  function getStepStatus(id: string): StepStatus {
    return stepStatuses[id] || 'pending';
  }

  return (
    <div className="max-w-5xl mx-auto space-y-8">
      <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }} className="flex items-center justify-between">
        <div className="space-y-2">
          <h1 className="text-3xl font-bold gradient-text">ETL Pipeline</h1>
          <p className="text-dark-400 text-sm">Generate code, validate safety, and execute transformations</p>
        </div>
        <button
          onClick={runFullPipeline}
          disabled={running || !stepStatuses['upload']}
          className="flex items-center gap-2 px-6 py-3 rounded-xl bg-gradient-to-r from-accent-blue to-accent-purple text-white text-sm font-medium hover:shadow-glow-blue transition-all disabled:opacity-40 disabled:cursor-not-allowed"
        >
          {running ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
          {running ? 'Running...' : 'Run Pipeline'}
        </button>
      </motion.div>

      {/* Pipeline Steps Visualization */}
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.1 }} className="float-card p-8">
        <div className="flex items-center justify-between">
          {STEPS.map((step, i) => {
            const status = getStepStatus(step.id);
            const Icon = step.icon;
            return (
              <div key={step.id} className="flex items-center">
                <motion.div
                  className="flex flex-col items-center gap-3"
                  initial={{ scale: 0.8, opacity: 0 }}
                  animate={{ scale: 1, opacity: 1 }}
                  transition={{ delay: i * 0.08 }}
                >
                  <div
                    className={`
                      w-14 h-14 rounded-2xl flex items-center justify-center transition-all duration-500 relative
                      ${status === 'done' ? 'shadow-lg' : ''}
                      ${status === 'active' ? 'animate-pulse' : ''}
                      ${status === 'error' ? 'bg-accent-rose/20 border-2 border-accent-rose/50' : ''}
                      ${status === 'pending' ? 'bg-dark-800 border border-dark-600' : ''}
                    `}
                    style={{
                      background: status === 'done' ? `${step.color}20` : status === 'active' ? `${step.color}30` : undefined,
                      borderColor: status === 'done' ? `${step.color}50` : status === 'active' ? step.color : undefined,
                      borderWidth: status === 'done' || status === 'active' ? '2px' : undefined,
                      boxShadow: status === 'done' ? `0 0 20px ${step.color}30` : undefined,
                    }}
                  >
                    {status === 'done' && <CheckCircle2 className="w-6 h-6" style={{ color: step.color }} />}
                    {status === 'active' && <Loader2 className="w-6 h-6 animate-spin" style={{ color: step.color }} />}
                    {status === 'error' && <AlertCircle className="w-6 h-6 text-accent-rose" />}
                    {status === 'pending' && <Icon className="w-6 h-6 text-dark-500" />}
                  </div>
                  <div className="text-center">
                    <p className={`text-xs font-semibold ${status === 'done' ? 'text-white' : status === 'active' ? 'text-white' : 'text-dark-500'}`}>
                      {step.label}
                    </p>
                    <p className="text-[10px] text-dark-500 mt-0.5 max-w-[80px]">{step.description}</p>
                  </div>
                </motion.div>
                {i < STEPS.length - 1 && (
                  <div className="w-12 mx-2 flex items-center -mt-8">
                    <div className={`h-0.5 w-full rounded transition-all duration-500 ${
                      getStepStatus(STEPS[i + 1].id) === 'done' || getStepStatus(STEPS[i + 1].id) === 'active'
                        ? 'bg-gradient-to-r from-accent-blue to-accent-purple'
                        : 'bg-dark-700'
                    }`} />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </motion.div>

      {/* Error */}
      {error && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="glass-card p-4 border-accent-rose/30 flex items-center gap-3">
          <AlertCircle className="w-5 h-5 text-accent-rose flex-shrink-0" />
          <p className="text-sm text-accent-rose">{error}</p>
        </motion.div>
      )}

      {/* Code Preview */}
      {codePreview && (
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-dark-300 uppercase tracking-wider">Generated Transformation Code</h3>
            <div className="flex items-center gap-4">
              <span className="text-xs text-dark-400">Confidence: <span className="text-white font-bold">{(codeConfidence * 100).toFixed(0)}%</span></span>
              {codeSafe !== null && (
                <span className={`flex items-center gap-1 text-xs font-medium ${codeSafe ? 'text-accent-green' : 'text-accent-rose'}`}>
                  <Shield className="w-3 h-3" />
                  {codeSafe ? 'Safe' : 'Unsafe'}
                </span>
              )}
            </div>
          </div>
          <div className="code-block p-4 max-h-80 overflow-auto">
            <pre className="text-dark-200 text-xs leading-relaxed whitespace-pre-wrap">{codePreview}</pre>
          </div>
        </motion.div>
      )}

      {/* Execution Result */}
      {executionResult && (
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="space-y-4">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-5 h-5 text-accent-green" />
            <h3 className="text-sm font-semibold text-dark-300 uppercase tracking-wider">Execution Complete</h3>
          </div>

          <div className="grid grid-cols-2 gap-4">
            {Object.entries(executionResult.outputs || {}).map(([obj, info]: [string, any]) => (
              <div key={obj} className="glass-card p-4">
                <div className="flex items-center justify-between mb-2">
                  <span className="font-medium text-white">{obj}</span>
                  <span className="text-xs px-2 py-0.5 rounded-full bg-accent-green/10 text-accent-green border border-accent-green/20">
                    {info.rows} rows
                  </span>
                </div>
                <p className="text-xs text-dark-400">{(info.columns || []).join(', ')}</p>
              </div>
            ))}
          </div>

          {(executionResult.exceptions || []).length > 0 && (
            <div className="glass-card p-4 border-accent-amber/30">
              <p className="text-sm text-accent-amber">
                {executionResult.exceptions.length} exception(s) flagged — <a href="/exceptions" className="underline">Review</a>
              </p>
            </div>
          )}

          <div className="text-center pt-4">
            <a href="/results" className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-gradient-to-r from-accent-green to-accent-cyan text-white text-sm font-medium hover:shadow-glow-cyan transition-all">
              View Results <ArrowRight className="w-4 h-4" />
            </a>
          </div>
        </motion.div>
      )}
    </div>
  );
}

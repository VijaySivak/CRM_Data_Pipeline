'use client';

import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { GitBranch, ArrowRight, Loader2, CheckCircle, Edit3, Save, RefreshCw } from 'lucide-react';
import { getPipelineState, generateMapping, updateMapping } from '@/lib/api';

interface FieldMapping {
  source_column: string | null;
  transformation: string | null;
  default_value: string | null;
}

interface ObjectMapping {
  field_mappings: Record<string, FieldMapping>;
}

interface MappingSpec {
  mappings: Record<string, ObjectMapping>;
  explanation: string;
  confidence: number;
}

const sfObjColors: Record<string, string> = {
  Account: '#3b82f6',
  Contact: '#8b5cf6',
  Lead: '#f59e0b',
  Opportunity: '#06b6d4',
};

export default function MappingPage() {
  const [mapping, setMapping] = useState<MappingSpec | null>(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [editedMapping, setEditedMapping] = useState<MappingSpec | null>(null);
  const [pipelineReady, setPipelineReady] = useState(false);

  useEffect(() => {
    loadState();
  }, []);

  async function loadState() {
    setLoading(true);
    try {
      const state = await getPipelineState();
      if (state.mapping_spec) {
        setMapping(state.mapping_spec);
        setEditedMapping(state.mapping_spec);
      }
      setPipelineReady(state.classified && state.profiled);
    } catch (e) {
      console.error(e);
    }
    setLoading(false);
  }

  async function handleGenerate() {
    setGenerating(true);
    try {
      const result = await generateMapping();
      setMapping(result.mapping);
      setEditedMapping(result.mapping);
    } catch (e) {
      console.error(e);
    }
    setGenerating(false);
  }

  async function handleSave() {
    if (!editedMapping) return;
    try {
      await updateMapping(editedMapping);
      setMapping(editedMapping);
      setEditMode(false);
    } catch (e) {
      console.error(e);
    }
  }

  function updateFieldSource(obj: string, field: string, value: string) {
    if (!editedMapping) return;
    const updated = JSON.parse(JSON.stringify(editedMapping));
    if (updated.mappings[obj]?.field_mappings[field]) {
      updated.mappings[obj].field_mappings[field].source_column = value || null;
    }
    setEditedMapping(updated);
  }

  const displayMapping = editMode ? editedMapping : mapping;

  return (
    <div className="max-w-5xl mx-auto space-y-8">
      <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }} className="flex items-center justify-between">
        <div className="space-y-2">
          <h1 className="text-3xl font-bold gradient-text">Schema Mapping</h1>
          <p className="text-dark-400 text-sm">AI-generated source → Salesforce field mappings</p>
        </div>
        <div className="flex items-center gap-3">
          {mapping && !editMode && (
            <button onClick={() => setEditMode(true)} className="flex items-center gap-2 px-4 py-2 rounded-xl bg-dark-800 border border-dark-600 text-sm text-dark-300 hover:text-white hover:border-accent-purple/50 transition-all">
              <Edit3 className="w-4 h-4" /> Edit
            </button>
          )}
          {editMode && (
            <>
              <button onClick={() => { setEditMode(false); setEditedMapping(mapping); }} className="px-4 py-2 rounded-xl bg-dark-800 border border-dark-600 text-sm text-dark-400 hover:text-white transition-all">
                Cancel
              </button>
              <button onClick={handleSave} className="flex items-center gap-2 px-4 py-2 rounded-xl bg-accent-green/20 border border-accent-green/30 text-sm text-accent-green hover:bg-accent-green/30 transition-all">
                <Save className="w-4 h-4" /> Save
              </button>
            </>
          )}
          {!mapping && pipelineReady && (
            <button onClick={handleGenerate} disabled={generating} className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-accent-blue to-accent-purple text-white text-sm font-medium hover:shadow-glow-blue transition-all disabled:opacity-50">
              {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <GitBranch className="w-4 h-4" />}
              {generating ? 'Generating...' : 'Generate Mapping'}
            </button>
          )}
          {mapping && (
            <button onClick={handleGenerate} disabled={generating} className="flex items-center gap-2 px-4 py-2 rounded-xl bg-dark-800 border border-dark-600 text-sm text-dark-300 hover:text-white transition-all disabled:opacity-50">
              <RefreshCw className={`w-4 h-4 ${generating ? 'animate-spin' : ''}`} /> Regenerate
            </button>
          )}
        </div>
      </motion.div>

      {loading && (
        <div className="flex items-center justify-center py-20">
          <Loader2 className="w-8 h-8 animate-spin text-accent-blue" />
        </div>
      )}

      {!loading && !mapping && !pipelineReady && (
        <div className="float-card p-12 text-center">
          <p className="text-dark-400">Upload and classify files first before generating mappings.</p>
          <a href="/" className="inline-block mt-4 text-accent-blue text-sm hover:underline">Go to Upload →</a>
        </div>
      )}

      {displayMapping && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
          {/* Confidence indicator */}
          <div className="glass-card p-4 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <CheckCircle className="w-5 h-5 text-accent-green" />
              <span className="text-sm text-dark-300">Mapping Confidence</span>
            </div>
            <div className="flex items-center gap-3">
              <div className="w-32 h-2 bg-dark-800 rounded-full overflow-hidden">
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${(displayMapping.confidence || 0) * 100}%` }}
                  className="h-full bg-gradient-to-r from-accent-green to-accent-cyan rounded-full"
                />
              </div>
              <span className="text-sm font-bold text-white">{((displayMapping.confidence || 0) * 100).toFixed(0)}%</span>
            </div>
          </div>

          {/* Explanation */}
          {displayMapping.explanation && (
            <div className="glass-card p-4">
              <p className="text-xs text-dark-400 uppercase tracking-wider mb-2">AI Explanation</p>
              <p className="text-sm text-dark-200 leading-relaxed">{displayMapping.explanation}</p>
            </div>
          )}

          {/* Mapping tables per SF object */}
          {Object.entries(displayMapping.mappings).map(([objName, objMap], idx) => (
            <motion.div
              key={objName}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.1 }}
              className="float-card overflow-hidden"
            >
              <div className="px-6 py-4 border-b border-dark-700 flex items-center gap-3" style={{ borderTopColor: sfObjColors[objName] || '#64748b', borderTopWidth: '3px' }}>
                <div className="w-8 h-8 rounded-lg flex items-center justify-center text-white text-xs font-bold" style={{ background: sfObjColors[objName] || '#64748b' }}>
                  {objName[0]}
                </div>
                <h3 className="text-lg font-semibold text-white">{objName}</h3>
                <span className="text-xs text-dark-400 ml-auto">
                  {Object.keys((objMap as ObjectMapping).field_mappings).length} fields
                </span>
              </div>
              <div className="overflow-x-auto">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Salesforce Field</th>
                      <th>Source Column</th>
                      <th>Transformation</th>
                      <th>Default</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries((objMap as ObjectMapping).field_mappings).map(([sfField, fm]) => {
                      const fieldMap = fm as FieldMapping;
                      return (
                        <tr key={sfField}>
                          <td className="font-medium text-white">{sfField}</td>
                          <td>
                            {editMode ? (
                              <input
                                type="text"
                                value={fieldMap.source_column || ''}
                                onChange={(e) => updateFieldSource(objName, sfField, e.target.value)}
                                className="bg-dark-800 border border-dark-600 rounded-lg px-3 py-1.5 text-sm text-white w-full focus:border-accent-blue/50 outline-none"
                              />
                            ) : (
                              <span className="flex items-center gap-2">
                                {fieldMap.source_column ? (
                                  <>
                                    <code className="text-accent-cyan text-xs bg-accent-cyan/10 px-2 py-0.5 rounded">{fieldMap.source_column}</code>
                                    <ArrowRight className="w-3 h-3 text-dark-500" />
                                  </>
                                ) : (
                                  <span className="text-dark-500 text-xs italic">unmapped</span>
                                )}
                              </span>
                            )}
                          </td>
                          <td className="text-dark-400 text-xs">{fieldMap.transformation || '—'}</td>
                          <td className="text-dark-400 text-xs">{fieldMap.default_value || '—'}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </motion.div>
          ))}

          <div className="text-center pt-4">
            <a href="/pipeline" className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-dark-800 border border-dark-600 text-white text-sm font-medium hover:border-accent-cyan/50 hover:shadow-glow-cyan transition-all duration-300">
              Continue to Pipeline →
            </a>
          </div>
        </motion.div>
      )}
    </div>
  );
}

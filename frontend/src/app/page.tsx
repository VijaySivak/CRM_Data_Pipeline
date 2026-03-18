'use client';

import { useState, useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { motion, AnimatePresence } from 'framer-motion';
import { Upload, FileText, CheckCircle, AlertCircle, Loader2, X, FileSpreadsheet } from 'lucide-react';
import { uploadFiles, classifyFiles, profileFiles } from '@/lib/api';

interface UploadedFile {
  filename: string;
  rows: number;
  columns: string[];
}

interface Classification {
  [filename: string]: {
    classification: string;
    confidence: number;
    method: string;
    row_count: number;
    columns?: string[];
  };
}

export default function UploadPage() {
  const [files, setFiles] = useState<File[]>([]);
  const [uploaded, setUploaded] = useState<UploadedFile[]>([]);
  const [classification, setClassification] = useState<Classification | null>(null);
  const [loading, setLoading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const onDrop = useCallback((acceptedFiles: File[]) => {
    const csvFiles = acceptedFiles.filter((f) => f.name.endsWith('.csv'));
    setFiles((prev) => [...prev, ...csvFiles]);
    setError(null);
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'text/csv': ['.csv'] },
    multiple: true,
  });

  const removeFile = (index: number) => {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleUpload = async () => {
    if (files.length === 0) return;
    setLoading('uploading');
    setError(null);
    try {
      const result = await uploadFiles(files);
      setUploaded(result.files);
      setLoading('classifying');
      const classResult = await classifyFiles();
      setClassification(classResult.classification);
      setLoading('profiling');
      await profileFiles();
      setLoading(null);
    } catch (e: any) {
      setError(e.message);
      setLoading(null);
    }
  };

  const sfObjColor: Record<string, string> = {
    Account: 'text-accent-blue bg-accent-blue/10 border-accent-blue/30',
    Contact: 'text-accent-purple bg-accent-purple/10 border-accent-purple/30',
    Lead: 'text-accent-amber bg-accent-amber/10 border-accent-amber/30',
    Opportunity: 'text-accent-cyan bg-accent-cyan/10 border-accent-cyan/30',
    Unified: 'text-accent-green bg-accent-green/10 border-accent-green/30',
    Unknown: 'text-dark-400 bg-dark-700/50 border-dark-600',
  };

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      {/* Header */}
      <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }} className="space-y-2">
        <h1 className="text-3xl font-bold gradient-text">Upload CRM Data</h1>
        <p className="text-dark-400 text-sm">
          Upload a single unified CSV or multiple CRM files (accounts, contacts, leads, opportunities)
        </p>
      </motion.div>

      {/* Dropzone */}
      <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 }}>
        <div
          {...getRootProps()}
          className={`
            float-card p-12 text-center cursor-pointer transition-all duration-300
            ${isDragActive ? 'border-accent-blue shadow-glow-blue scale-[1.01]' : ''}
          `}
        >
          <input {...getInputProps()} />
          <div className="flex flex-col items-center gap-4">
            <div className={`
              w-16 h-16 rounded-2xl flex items-center justify-center transition-all duration-300
              ${isDragActive
                ? 'bg-accent-blue/20 shadow-glow-blue'
                : 'bg-dark-800 border border-dark-600'
              }
            `}>
              <Upload className={`w-7 h-7 ${isDragActive ? 'text-accent-blue' : 'text-dark-400'}`} />
            </div>
            <div>
              <p className="text-white font-medium">
                {isDragActive ? 'Drop your files here' : 'Drag & drop CSV files'}
              </p>
              <p className="text-dark-400 text-sm mt-1">or click to browse</p>
            </div>
          </div>
        </div>
      </motion.div>

      {/* File List */}
      <AnimatePresence>
        {files.length > 0 && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="space-y-3"
          >
            <h3 className="text-sm font-semibold text-dark-300 uppercase tracking-wider">
              Selected Files ({files.length})
            </h3>
            {files.map((file, i) => (
              <motion.div
                key={file.name + i}
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: i * 0.05 }}
                className="glass-card p-4 flex items-center justify-between"
              >
                <div className="flex items-center gap-3">
                  <FileSpreadsheet className="w-5 h-5 text-accent-green" />
                  <div>
                    <p className="text-sm font-medium text-white">{file.name}</p>
                    <p className="text-xs text-dark-400">{(file.size / 1024).toFixed(1)} KB</p>
                  </div>
                </div>
                <button onClick={() => removeFile(i)} className="text-dark-500 hover:text-accent-rose transition-colors">
                  <X className="w-4 h-4" />
                </button>
              </motion.div>
            ))}

            <button
              onClick={handleUpload}
              disabled={loading !== null}
              className={`
                w-full py-3 rounded-xl font-medium text-sm transition-all duration-300
                ${loading
                  ? 'bg-dark-700 text-dark-400 cursor-wait'
                  : 'bg-gradient-to-r from-accent-blue to-accent-purple text-white hover:shadow-glow-blue hover:scale-[1.01]'
                }
              `}
            >
              {loading === 'uploading' && <span className="flex items-center justify-center gap-2"><Loader2 className="w-4 h-4 animate-spin" /> Uploading...</span>}
              {loading === 'classifying' && <span className="flex items-center justify-center gap-2"><Loader2 className="w-4 h-4 animate-spin" /> Classifying files...</span>}
              {loading === 'profiling' && <span className="flex items-center justify-center gap-2"><Loader2 className="w-4 h-4 animate-spin" /> Profiling data...</span>}
              {!loading && 'Upload & Classify'}
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Error */}
      {error && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="glass-card p-4 border-accent-rose/30 flex items-center gap-3">
          <AlertCircle className="w-5 h-5 text-accent-rose flex-shrink-0" />
          <p className="text-sm text-accent-rose">{error}</p>
        </motion.div>
      )}

      {/* Classification Results */}
      <AnimatePresence>
        {classification && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="space-y-4"
          >
            <div className="flex items-center gap-2">
              <CheckCircle className="w-5 h-5 text-accent-green" />
              <h3 className="text-sm font-semibold text-dark-300 uppercase tracking-wider">
                Classification Results
              </h3>
            </div>

            <div className="grid gap-4">
              {Object.entries(classification).map(([fname, info], i) => (
                <motion.div
                  key={fname}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.1 }}
                  className="float-card p-5"
                >
                  <div className="flex items-start justify-between">
                    <div className="flex items-center gap-3">
                      <FileText className="w-5 h-5 text-dark-400" />
                      <div>
                        <p className="font-medium text-white">{fname}</p>
                        <p className="text-xs text-dark-400 mt-1">
                          {info.row_count} rows &bull; Method: {info.method}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className={`
                        px-3 py-1 rounded-full text-xs font-semibold border
                        ${sfObjColor[info.classification] || sfObjColor.Unknown}
                      `}>
                        {info.classification}
                      </span>
                      <div className="text-right">
                        <p className="text-xs text-dark-400">Confidence</p>
                        <p className="text-sm font-bold text-white">{(info.confidence * 100).toFixed(0)}%</p>
                      </div>
                    </div>
                  </div>

                  {/* Confidence bar */}
                  <div className="mt-3 h-1.5 bg-dark-800 rounded-full overflow-hidden">
                    <motion.div
                      initial={{ width: 0 }}
                      animate={{ width: `${info.confidence * 100}%` }}
                      transition={{ duration: 0.8, delay: i * 0.1 + 0.3 }}
                      className="h-full bg-gradient-to-r from-accent-blue to-accent-purple rounded-full"
                    />
                  </div>
                </motion.div>
              ))}
            </div>

            <div className="text-center pt-4">
              <a
                href="/mapping"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-dark-800 border border-dark-600 text-white text-sm font-medium hover:border-accent-blue/50 hover:shadow-glow-blue transition-all duration-300"
              >
                Continue to Mapping →
              </a>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

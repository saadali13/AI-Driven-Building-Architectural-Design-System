import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle, Check, Loader2, RefreshCw } from 'lucide-react';
import './RefineFrame.css';

export type RefineFrameStatus = 'queued' | 'generating' | 'complete' | 'error';

export interface RefineFrameProps {
  status: RefineFrameStatus;
  src?: string;
  alt?: string;
  aspectRatio?: string;
  width?: number | string;
  statusLabel?: string;
  errorMessage?: string;
  onRetry?: () => void;
  retryLabel?: string;
  className?: string;
  children?: React.ReactNode;
}

export const RefineFrame: React.FC<RefineFrameProps> = ({
  status,
  src,
  alt = 'Generated preview',
  aspectRatio = '16 / 9',
  width = '100%',
  statusLabel,
  errorMessage,
  onRetry,
  retryLabel = 'Try again',
  className = '',
  children,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [revealed, setRevealed] = useState(status === 'complete');

  useEffect(() => {
    if (status !== 'complete') {
      setRevealed(false);
      return;
    }

    const reduced =
      typeof window !== 'undefined' &&
      window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced) {
      setRevealed(true);
      return;
    }

    const canvas = canvasRef.current;
    if (!canvas) {
      setRevealed(true);
      return;
    }
    const ctx = canvas.getContext('2d');
    if (!ctx) {
      setRevealed(true);
      return;
    }

    const cols = 16;
    const rows = 9;
    canvas.width = cols * 16;
    canvas.height = rows * 16;
    const cells: { x: number; y: number }[] = [];
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        cells.push({ x: c * 16, y: r * 16 });
      }
    }
    // Shuffle deterministically-ish for mosaic dissolve
    for (let i = cells.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      const tmp = cells[i];
      cells[i] = cells[j];
      cells[j] = tmp;
    }

    ctx.fillStyle = '#181a17';
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    let raf = 0;
    let idx = 0;
    const step = () => {
      const batch = Math.max(4, Math.ceil(cells.length / 18));
      for (let k = 0; k < batch && idx < cells.length; k++, idx++) {
        const cell = cells[idx];
        ctx.clearRect(cell.x, cell.y, 16, 16);
      }
      if (idx < cells.length) {
        raf = requestAnimationFrame(step);
      } else {
        setRevealed(true);
      }
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [status, src]);

  const widthStyle = typeof width === 'number' ? `${width}px` : width;

  return (
    <div
      className={`refine-frame ${className}`.trim()}
      style={
        {
          '--rf-w': widthStyle,
          '--rf-ar': aspectRatio,
        } as React.CSSProperties
      }
    >
      {status === 'complete' && (
        <div className="refine-frame__content">
          {children ? children : src ? <img src={src} alt={alt} className="refine-frame__img" /> : null}
          <canvas
            ref={canvasRef}
            aria-hidden="true"
            className={`refine-frame__mosaic ${revealed ? 'refine-frame__mosaic--done' : ''}`}
          />
        </div>
      )}

      {(status === 'queued' || status === 'generating') && (
        <div className="refine-frame__overlay" role="status" aria-live="polite">
          <span className="refine-frame__badge refine-frame__badge--accent">
            <Loader2 size={14} className="refine-frame__spin" />
            <span>{status === 'queued' ? 'Ready' : 'Generating'}</span>
          </span>
          {statusLabel && <p className="refine-frame__message">{statusLabel}</p>}
        </div>
      )}

      {status === 'error' && (
        <div className="refine-frame__overlay" role="alert">
          <span className="refine-frame__badge refine-frame__badge--error">
            <AlertTriangle size={14} />
            <span>Could not render</span>
          </span>
          {errorMessage && <p className="refine-frame__message">{errorMessage}</p>}
          {onRetry && (
            <button type="button" className="refine-frame__retry" onClick={onRetry}>
              <RefreshCw size={13} />
              <span>{retryLabel}</span>
            </button>
          )}
        </div>
      )}

      {status === 'complete' && revealed && (
        <span
          className="refine-frame__badge"
          style={{ position: 'absolute', top: 10, left: 10, zIndex: 4, pointerEvents: 'none' }}
        >
          <Check size={12} />
          <span>Ready</span>
        </span>
      )}
    </div>
  );
};

export default RefineFrame;

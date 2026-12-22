import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  ArrowUp,
  Check,
  ChevronDown,
  FileText,
  Globe,
  Mic,
  Paperclip,
  Plus,
  Sparkles,
  Square,
  X,
} from 'lucide-react';
import './PromptBar.css';

export interface PromptBarOption {
  id: string;
  label: string;
  description?: string;
}

export interface PromptBarCommand {
  name: string;
  description: string;
  insert?: string;
}

export interface PromptBarSource {
  id: string;
  label: string;
  type?: 'file' | 'web';
}

export interface PromptBarSendPayload {
  text: string;
  model?: string;
  effort?: string;
  files: File[];
}

export interface PromptBarProps {
  placeholder?: string;
  value?: string;
  onChange?: (value: string) => void;
  onSend?: (payload: PromptBarSendPayload) => void;
  onStop?: () => void;
  onDictate?: () => void;
  busy?: boolean;
  disabled?: boolean;
  width?: number | string;
  models?: PromptBarOption[];
  efforts?: PromptBarOption[];
  commands?: PromptBarCommand[];
  sources?: PromptBarSource[];
  className?: string;
}

export const PromptBar: React.FC<PromptBarProps> = ({
  placeholder = 'Ask anything... Type / for commands',
  value: controlledValue,
  onChange,
  onSend,
  onStop,
  onDictate,
  busy = false,
  disabled = false,
  width = '100%',
  models = [],
  efforts = [],
  commands = [],
  sources = [],
  className = '',
}) => {
  const prefersReducedMotion = useReducedMotion();
  const [internalValue, setInternalValue] = useState('');
  const text = controlledValue !== undefined ? controlledValue : internalValue;
  const setText = (next: string) => {
    if (controlledValue === undefined) setInternalValue(next);
    onChange?.(next);
  };

  const [selectedModel, setSelectedModel] = useState<string>(models[0]?.id ?? '');
  const [selectedEffort, setSelectedEffort] = useState<string>(efforts[0]?.id ?? '');
  const [openMenu, setOpenMenu] = useState<'model' | 'effort' | 'sources' | null>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [cmdIndex, setCmdIndex] = useState(0);

  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const rootRef = useRef<HTMLDivElement | null>(null);

  const slashQuery = useMemo(() => {
    if (!commands.length) return null;
    const match = text.match(/^\/([^\s]*)$/);
    return match ? match[1].toLowerCase() : null;
  }, [text, commands.length]);

  const filteredCommands = useMemo(() => {
    if (slashQuery === null) return [];
    return commands.filter(
      (c) =>
        c.name.toLowerCase().includes(slashQuery) ||
        c.description.toLowerCase().includes(slashQuery)
    );
  }, [commands, slashQuery]);

  useEffect(() => {
    setCmdIndex(0);
  }, [slashQuery]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 180)}px`;
  }, [text]);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpenMenu(null);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const applyCommand = (cmd: PromptBarCommand) => {
    const next = cmd.insert ?? `${cmd.name} `;
    setText(next);
    setOpenMenu(null);
    requestAnimationFrame(() => {
      const el = textareaRef.current;
      if (el) {
        el.focus();
        el.setSelectionRange(next.length, next.length);
      }
    });
  };

  const triggerSend = () => {
    if (busy) {
      onStop?.();
      return;
    }
    const trimmed = text.trim();
    if ((!trimmed && files.length === 0) || disabled) return;
    onSend?.({
      text: trimmed,
      model: selectedModel || undefined,
      effort: selectedEffort || undefined,
      files,
    });
    if (controlledValue === undefined) setInternalValue('');
    onChange?.('');
    setFiles([]);
    setOpenMenu(null);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (filteredCommands.length > 0 && slashQuery !== null) {
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        setCmdIndex((i) => (i + 1) % filteredCommands.length);
        return;
      }
      if (e.key === 'ArrowUp') {
        e.preventDefault();
        setCmdIndex((i) => (i - 1 + filteredCommands.length) % filteredCommands.length);
        return;
      }
      if (e.key === 'Enter' || e.key === 'Tab') {
        e.preventDefault();
        applyCommand(filteredCommands[cmdIndex]);
        return;
      }
      if (e.key === 'Escape') {
        e.preventDefault();
        setText('');
        return;
      }
    }

    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (!busy) triggerSend();
    }
  };

  const widthStyle = typeof width === 'number' ? `${width}px` : width;
  const activeModel = models.find((m) => m.id === selectedModel);
  const activeEffort = efforts.find((ef) => ef.id === selectedEffort);
  const canSend = busy ? Boolean(onStop) : Boolean((text.trim() || files.length > 0) && !disabled);

  return (
    <div
      ref={rootRef}
      className={`prompt-bar ${className}`.trim()}
      style={{ '--pb-w': widthStyle } as React.CSSProperties}
    >
      <AnimatePresence>
        {slashQuery !== null && filteredCommands.length > 0 && (
          <motion.div
            key="cmd-menu"
            role="listbox"
            aria-label="Assistant commands"
            className="prompt-bar__popover"
            initial={prefersReducedMotion ? false : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 4 }}
            transition={{ duration: 0.14 }}
          >
            {filteredCommands.map((cmd, idx) => (
              <button
                key={cmd.name}
                type="button"
                role="option"
                aria-selected={idx === cmdIndex}
                className={`prompt-bar__menu-item ${
                  idx === cmdIndex ? 'prompt-bar__menu-item--active' : ''
                }`}
                onClick={() => applyCommand(cmd)}
              >
                <span className="prompt-bar__cmd-name">{cmd.name}</span>
                <span className="prompt-bar__cmd-desc">{cmd.description}</span>
              </button>
            ))}
          </motion.div>
        )}

        {openMenu === 'sources' && sources.length > 0 && (
          <motion.div
            key="sources-menu"
            className="prompt-bar__popover prompt-bar__popover--narrow"
            initial={prefersReducedMotion ? false : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 4 }}
            transition={{ duration: 0.14 }}
          >
            {sources.map((src) => (
              <button
                key={src.id}
                type="button"
                className="prompt-bar__menu-item"
                onClick={() => {
                  if (src.type === 'file') fileInputRef.current?.click();
                  setOpenMenu(null);
                }}
              >
                <span className="inline-flex items-center gap-2">
                  {src.type === 'web' ? <Globe size={14} /> : <Paperclip size={14} />}
                  <span>{src.label}</span>
                </span>
              </button>
            ))}
          </motion.div>
        )}

        {openMenu === 'model' && models.length > 0 && (
          <motion.div
            key="model-menu"
            className="prompt-bar__popover prompt-bar__popover--narrow"
            initial={prefersReducedMotion ? false : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 4 }}
            transition={{ duration: 0.14 }}
          >
            {models.map((m) => (
              <button
                key={m.id}
                type="button"
                className="prompt-bar__menu-item"
                onClick={() => {
                  setSelectedModel(m.id);
                  setOpenMenu(null);
                }}
              >
                <span>{m.label}</span>
                {m.id === selectedModel && <Check size={14} />}
              </button>
            ))}
          </motion.div>
        )}

        {openMenu === 'effort' && efforts.length > 0 && (
          <motion.div
            key="effort-menu"
            className="prompt-bar__popover prompt-bar__popover--narrow"
            initial={prefersReducedMotion ? false : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 4 }}
            transition={{ duration: 0.14 }}
          >
            {efforts.map((ef) => (
              <button
                key={ef.id}
                type="button"
                className="prompt-bar__menu-item"
                onClick={() => {
                  setSelectedEffort(ef.id);
                  setOpenMenu(null);
                }}
              >
                <span>{ef.label}</span>
                {ef.id === selectedEffort && <Check size={14} />}
              </button>
            ))}
          </motion.div>
        )}
      </AnimatePresence>

      {files.length > 0 && (
        <div className="prompt-bar__chips">
          {files.map((f, idx) => (
            <span key={`${f.name}-${idx}`} className="prompt-bar__chip">
              <FileText size={12} />
              <span>{f.name}</span>
              <button
                type="button"
                aria-label={`Remove ${f.name}`}
                onClick={() => setFiles((prev) => prev.filter((_, i) => i !== idx))}
              >
                <X size={12} />
              </button>
            </span>
          ))}
        </div>
      )}

      <textarea
        ref={textareaRef}
        rows={1}
        className="prompt-bar__input"
        value={text}
        disabled={disabled || busy}
        placeholder={placeholder}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={handleKeyDown}
        aria-label="Design assistant message"
      />

      <input
        ref={fileInputRef}
        type="file"
        multiple
        hidden
        onChange={(e) => {
          const picked = Array.from(e.target.files || []);
          if (picked.length) setFiles((prev) => [...prev, ...picked]);
          e.target.value = '';
        }}
      />

      <div className="prompt-bar__footer">
        <div className="prompt-bar__left">
          {sources.length > 0 && (
            <button
              type="button"
              className="prompt-bar__pill-btn prompt-bar__pill-btn--icon"
              aria-label="Attach or add source"
              onClick={() => setOpenMenu((m) => (m === 'sources' ? null : 'sources'))}
            >
              <Plus size={14} />
            </button>
          )}
          {models.length > 0 && activeModel && (
            <button
              type="button"
              className="prompt-bar__pill-btn"
              onClick={() => setOpenMenu((m) => (m === 'model' ? null : 'model'))}
            >
              <Sparkles size={13} />
              <span>{activeModel.label}</span>
              <ChevronDown size={13} />
            </button>
          )}
          {efforts.length > 0 && activeEffort && (
            <button
              type="button"
              className="prompt-bar__pill-btn"
              onClick={() => setOpenMenu((m) => (m === 'effort' ? null : 'effort'))}
            >
              <span>{activeEffort.label}</span>
              <ChevronDown size={13} />
            </button>
          )}
          {commands.length > 0 && (
            <button
              type="button"
              className="prompt-bar__pill-btn"
              onClick={() => {
                setText('/');
                textareaRef.current?.focus();
              }}
            >
              <span>/ Commands</span>
            </button>
          )}
        </div>

        <div className="prompt-bar__right">
          {onDictate && (
            <button
              type="button"
              className="prompt-bar__pill-btn prompt-bar__pill-btn--icon"
              aria-label="Voice input"
              onClick={onDictate}
            >
              <Mic size={14} />
            </button>
          )}
          <button
            type="button"
            className="prompt-bar__send"
            aria-label={busy ? 'Stop' : 'Send'}
            disabled={!canSend}
            onClick={triggerSend}
          >
            {busy ? <Square size={12} fill="currentColor" /> : <ArrowUp size={15} />}
          </button>
        </div>
      </div>
    </div>
  );
};

export default PromptBar;

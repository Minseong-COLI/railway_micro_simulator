import useToastStore from '../../store/toastStore';
import { X, AlertCircle, Info } from '../../utils/icons';

const TYPE_STYLES = {
  error: { bg: 'var(--color-danger)', icon: AlertCircle },
  success: { bg: 'var(--color-success)', icon: Info },
  info: { bg: 'var(--color-info)', icon: Info },
};

export default function ToastContainer() {
  const toasts = useToastStore((s) => s.toasts);
  const removeToast = useToastStore((s) => s.removeToast);

  if (toasts.length === 0) return null;

  return (
    <div style={{
      position: 'fixed', bottom: 16, right: 16, zIndex: 9999,
      display: 'flex', flexDirection: 'column', gap: 8, maxWidth: 400,
    }}>
      {toasts.map((t) => {
        const cfg = TYPE_STYLES[t.type] || TYPE_STYLES.error;
        const Icon = cfg.icon;
        return (
          <div key={t.id} style={{
            display: 'flex', alignItems: 'flex-start', gap: 8,
            padding: '10px 14px', borderRadius: 8,
            background: 'var(--color-surface)', color: 'var(--color-text)',
            boxShadow: '0 4px 12px rgba(0,0,0,0.15)',
            borderLeft: `4px solid ${cfg.bg}`,
            fontSize: 13, lineHeight: 1.4,
            animation: 'toast-in 0.2s ease-out',
          }}>
            <Icon size={16} style={{ color: cfg.bg, flexShrink: 0, marginTop: 1 }} />
            <span style={{ flex: 1 }}>{t.message}</span>
            <button
              onClick={() => removeToast(t.id)}
              style={{ background: 'none', border: 'none', cursor: 'pointer', padding: 0, color: 'var(--color-text-muted)' }}
            >
              <X size={14} />
            </button>
          </div>
        );
      })}
    </div>
  );
}

import { useState, useMemo } from 'react';
import { X, Search } from '../../utils/icons';

export default function TrainSelector({ schedules, selected, onChange, onClose }) {
  const [search, setSearch] = useState('');

  const trains = useMemo(() => {
    return schedules.map((s) => ({
      trn_no: s.trn_no,
      direction: s.direction,
    }));
  }, [schedules]);

  const filtered = useMemo(() => {
    if (!search) return trains;
    return trains.filter((t) =>
      t.trn_no.toLowerCase().includes(search.toLowerCase())
    );
  }, [trains, search]);

  const selectedSet = useMemo(() => new Set(selected || []), [selected]);
  const allSelected = !selected || selected.length === trains.length;

  const toggle = (trn_no) => {
    if (allSelected) {
      // Switch to individual selection mode: select all except this one
      onChange(trains.filter((t) => t.trn_no !== trn_no).map((t) => t.trn_no));
    } else if (selectedSet.has(trn_no)) {
      const next = selected.filter((t) => t !== trn_no);
      onChange(next);
    } else {
      const next = [...selected, trn_no];
      onChange(next.length === trains.length ? null : next);
    }
  };

  const selectAll = () => {
    if (allSelected) onChange([]);   // deselect all
    else onChange(null);             // select all (null = all)
  };

  return (
    <div style={{
      marginBottom: 8,
      border: '1px solid var(--color-border)',
      borderRadius: 'var(--radius-md)',
      background: 'var(--color-surface)',
      maxHeight: 240,
      display: 'flex',
      flexDirection: 'column',
    }}>
      {/* Header */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        padding: '6px 8px',
        borderBottom: '1px solid var(--color-border-light)',
        gap: 4,
      }}>
        <Search size={14} style={{ color: 'var(--color-text-muted)' }} />
        <input
          type="text"
          placeholder="열차번호 검색"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{ flex: 1, border: 'none', outline: 'none', fontSize: 12, padding: '2px 4px' }}
        />
        <button className="btn-icon" onClick={onClose}><X size={14} /></button>
      </div>

      {/* Select all */}
      <label style={{
        display: 'flex', alignItems: 'center', gap: 6,
        padding: '4px 8px', fontSize: 12, cursor: 'pointer',
        borderBottom: '1px solid var(--color-border-light)',
      }}>
        <input
          type="checkbox"
          checked={allSelected}
          onChange={selectAll}
        />
        전체 선택 ({trains.length}편)
      </label>

      {/* List */}
      <div style={{ overflow: 'auto', flex: 1 }}>
        {filtered.map((t) => (
          <label
            key={t.trn_no}
            style={{
              display: 'flex', alignItems: 'center', gap: 6,
              padding: '2px 8px', fontSize: 12, cursor: 'pointer',
            }}
          >
            <input
              type="checkbox"
              checked={allSelected || selectedSet.has(t.trn_no)}
              onChange={() => toggle(t.trn_no)}
            />
            <span className="mono">{t.trn_no}</span>
            <span style={{
              fontSize: 10,
              color: t.direction === 'DOWN' ? 'var(--color-primary)' : 'var(--color-danger)',
            }}>
              {t.direction === 'DOWN' ? '하행' : '상행'}
            </span>
          </label>
        ))}
      </div>
    </div>
  );
}

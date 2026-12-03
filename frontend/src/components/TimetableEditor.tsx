import React from 'react';
import { ClassTimetableRow } from '../types';
import { Plus, Trash2 } from 'lucide-react';

interface TimetableEditorProps {
  rows: ClassTimetableRow[];
  onChange: (rows: ClassTimetableRow[]) => void;
}

const EMPTY_ROW: ClassTimetableRow = {
  us_day: '',
  india_day: '',
  availability: '',
  us_time: '',
  indian_time: '',
  topics: '',
};

/**
 * Reusable 6-column timetable editor for Admin Student Add/Edit modals:
 * US Day (CST), India Day (IST), Availability, US Time, Indian Time, Topics.
 */
export const TimetableEditor: React.FC<TimetableEditorProps> = ({ rows, onChange }) => {
  const handleAddRow = () => {
    onChange([...rows, { ...EMPTY_ROW }]);
  };

  const handleRemoveRow = (idx: number) => {
    onChange(rows.filter((_, i) => i !== idx));
  };

  const handleFieldChange = (idx: number, field: keyof ClassTimetableRow, value: string) => {
    const next = rows.map((row, i) => (i === idx ? { ...row, [field]: value } : row));
    onChange(next);
  };

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-bold text-slate-800">
          Structured Class Timetable (US / India Schedule)
        </span>
        <button
          type="button"
          onClick={handleAddRow}
          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-bold bg-slate-900 hover:bg-slate-800 text-amber-300 shadow-2xs transition-colors"
        >
          <Plus className="w-3.5 h-3.5" />
          Add Row
        </button>
      </div>

      {rows.length === 0 ? (
        <div className="p-3 bg-white border border-dashed border-slate-300 rounded-lg text-[11px] text-slate-500 text-center">
          No timetable rows added yet. Click <strong>Add Row</strong> to add US Day, India Day, Availability, US Time, Indian Time, and Topics.
        </div>
      ) : (
        <div className="border border-slate-200 rounded-xl overflow-x-auto bg-white">
          <table className="w-full text-left text-[11px] min-w-[680px]">
            <thead className="bg-slate-50 text-slate-600 font-bold uppercase text-[10px] border-b border-slate-200">
              <tr>
                <th className="py-2 px-2">US Day (CST)</th>
                <th className="py-2 px-2">India Day (IST)</th>
                <th className="py-2 px-2">Availability</th>
                <th className="py-2 px-2">US Time</th>
                <th className="py-2 px-2">Indian Time</th>
                <th className="py-2 px-2">Topics / Subject</th>
                <th className="py-2 px-2 w-8"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((row, idx) => (
                <tr key={idx}>
                  <td className="p-1.5">
                    <input
                      type="text"
                      value={row.us_day}
                      onChange={(e) => handleFieldChange(idx, 'us_day', e.target.value)}
                      placeholder="Monday"
                      className="w-full px-2 py-1 border border-slate-200 rounded text-[11px] focus:ring-1 focus:ring-amber-400 focus:outline-none"
                    />
                  </td>
                  <td className="p-1.5">
                    <input
                      type="text"
                      value={row.india_day}
                      onChange={(e) => handleFieldChange(idx, 'india_day', e.target.value)}
                      placeholder="Mon eve -> Tue AM"
                      className="w-full px-2 py-1 border border-slate-200 rounded text-[11px] focus:ring-1 focus:ring-amber-400 focus:outline-none"
                    />
                  </td>
                  <td className="p-1.5">
                    <input
                      type="text"
                      value={row.availability}
                      onChange={(e) => handleFieldChange(idx, 'availability', e.target.value)}
                      placeholder="6:30 PM - 2:30 AM"
                      className="w-full px-2 py-1 border border-slate-200 rounded text-[11px] focus:ring-1 focus:ring-amber-400 focus:outline-none"
                    />
                  </td>
                  <td className="p-1.5">
                    <input
                      type="text"
                      value={row.us_time}
                      onChange={(e) => handleFieldChange(idx, 'us_time', e.target.value)}
                      placeholder="7:00 AM - 8:00 AM CST"
                      className="w-full px-2 py-1 border border-slate-200 rounded text-[11px] focus:ring-1 focus:ring-amber-400 focus:outline-none"
                    />
                  </td>
                  <td className="p-1.5">
                    <input
                      type="text"
                      value={row.indian_time}
                      onChange={(e) => handleFieldChange(idx, 'indian_time', e.target.value)}
                      placeholder="6:30 PM - 7:30 PM IST"
                      className="w-full px-2 py-1 border border-slate-200 rounded text-[11px] focus:ring-1 focus:ring-amber-400 focus:outline-none"
                    />
                  </td>
                  <td className="p-1.5">
                    <input
                      type="text"
                      value={row.topics}
                      onChange={(e) => handleFieldChange(idx, 'topics', e.target.value)}
                      placeholder="Verbal / C/O & B/B"
                      className="w-full px-2 py-1 border border-slate-200 rounded text-[11px] focus:ring-1 focus:ring-amber-400 focus:outline-none"
                    />
                  </td>
                  <td className="p-1.5 text-center">
                    <button
                      type="button"
                      onClick={() => handleRemoveRow(idx)}
                      className="p-1 text-rose-500 hover:text-rose-700 hover:bg-rose-50 rounded"
                      title="Remove row"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

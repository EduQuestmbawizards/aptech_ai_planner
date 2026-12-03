import React from 'react';
import { ClassTimetableRow, ClassTimetableSlot } from '../types';
import { Plus, Trash2, Clock } from 'lucide-react';

interface TimetableEditorProps {
  rows: ClassTimetableRow[];
  onChange: (rows: ClassTimetableRow[]) => void;
}

const EMPTY_SLOT: ClassTimetableSlot = {
  topics: '',
  teacher: '',
  us_time: '',
  indian_time: '',
};

const EMPTY_ROW: ClassTimetableRow = {
  us_day: '',
  india_day: '',
  availability: '',
  us_time: '',
  indian_time: '',
  topics: '',
  sessions: [{ ...EMPTY_SLOT }],
};

export const normalizeTimetableSlots = (row: ClassTimetableRow): ClassTimetableSlot[] => {
  if (row.sessions && row.sessions.length > 0) {
    return row.sessions;
  }
  return [
    {
      topics: row.topics || '',
      teacher: '',
      us_time: row.us_time || '',
      indian_time: row.indian_time || '',
    },
  ];
};

/**
 * Reusable US/India Class Timetable Editor supporting multiple teacher/module
 * timing slots per day.
 */
export const TimetableEditor: React.FC<TimetableEditorProps> = ({ rows, onChange }) => {
  const handleAddDay = () => {
    onChange([...rows, { ...EMPTY_ROW, sessions: [{ ...EMPTY_SLOT }] }]);
  };

  const handleRemoveDay = (idx: number) => {
    onChange(rows.filter((_, i) => i !== idx));
  };

  const handleDayFieldChange = (
    idx: number,
    field: 'us_day' | 'india_day' | 'availability',
    value: string
  ) => {
    onChange(rows.map((row, i) => (i === idx ? { ...row, [field]: value } : row)));
  };

  const handleAddSlot = (dayIdx: number) => {
    onChange(
      rows.map((row, i) => {
        if (i !== dayIdx) return row;
        const currentSlots = normalizeTimetableSlots(row);
        return { ...row, sessions: [...currentSlots, { ...EMPTY_SLOT }] };
      })
    );
  };

  const handleRemoveSlot = (dayIdx: number, slotIdx: number) => {
    onChange(
      rows.map((row, i) => {
        if (i !== dayIdx) return row;
        const currentSlots = normalizeTimetableSlots(row);
        if (currentSlots.length <= 1) return row;
        const nextSlots = currentSlots.filter((_, sIdx) => sIdx !== slotIdx);
        return {
          ...row,
          sessions: nextSlots,
          topics: nextSlots[0]?.topics || '',
          us_time: nextSlots[0]?.us_time || '',
          indian_time: nextSlots[0]?.indian_time || '',
        };
      })
    );
  };

  const handleSlotChange = (
    dayIdx: number,
    slotIdx: number,
    field: keyof ClassTimetableSlot,
    value: string
  ) => {
    onChange(
      rows.map((row, i) => {
        if (i !== dayIdx) return row;
        const currentSlots = normalizeTimetableSlots(row);
        const nextSlots = currentSlots.map((slot, sIdx) =>
          sIdx === slotIdx ? { ...slot, [field]: value } : slot
        );
        return {
          ...row,
          sessions: nextSlots,
          topics: nextSlots[0]?.topics || '',
          us_time: nextSlots[0]?.us_time || '',
          indian_time: nextSlots[0]?.indian_time || '',
        };
      })
    );
  };

  return (
    <div className="space-y-2.5">
      <div className="flex items-center justify-between gap-2">
        <div>
          <span className="text-[11px] font-bold text-slate-800 block">
            Structured Class Timetable (US / India Schedule)
          </span>
          <span className="text-[10px] text-slate-500">
            Add each day, then add multiple module/teacher timing slots for that day if different teachers teach at different times.
          </span>
        </div>
        <button
          type="button"
          onClick={handleAddDay}
          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-bold bg-slate-900 hover:bg-slate-800 text-amber-300 shadow-2xs transition-colors shrink-0"
        >
          <Plus className="w-3.5 h-3.5" />
          Add Day
        </button>
      </div>

      {rows.length === 0 ? (
        <div className="p-3 bg-white border border-dashed border-slate-300 rounded-lg text-[11px] text-slate-500 text-center">
          No timetable days added yet. Click <strong>Add Day</strong> to add US Day, India Day, Availability, and multiple Teacher / Module timings.
        </div>
      ) : (
        <div className="space-y-3">
          {rows.map((row, dayIdx) => {
            const slots = normalizeTimetableSlots(row);
            return (
              <div
                key={dayIdx}
                className="bg-white border border-slate-200 rounded-xl p-3 space-y-2.5 shadow-2xs"
              >
                {/* Day Header Inputs */}
                <div className="grid grid-cols-1 sm:grid-cols-12 gap-2 items-end">
                  <div className="sm:col-span-3">
                    <label className="block text-[10px] font-bold uppercase text-slate-500 mb-0.5">
                      US Day (CST)
                    </label>
                    <input
                      type="text"
                      value={row.us_day}
                      onChange={(e) => handleDayFieldChange(dayIdx, 'us_day', e.target.value)}
                      placeholder="Monday"
                      className="w-full px-2.5 py-1.5 border border-slate-200 rounded-lg text-xs font-semibold focus:ring-1 focus:ring-amber-400 focus:outline-none"
                    />
                  </div>
                  <div className="sm:col-span-5">
                    <label className="block text-[10px] font-bold uppercase text-slate-500 mb-0.5">
                      India Day (IST)
                    </label>
                    <input
                      type="text"
                      value={row.india_day}
                      onChange={(e) => handleDayFieldChange(dayIdx, 'india_day', e.target.value)}
                      placeholder="Monday evening -> Tuesday early morning"
                      className="w-full px-2.5 py-1.5 border border-slate-200 rounded-lg text-xs focus:ring-1 focus:ring-amber-400 focus:outline-none"
                    />
                  </div>
                  <div className="sm:col-span-3">
                    <label className="block text-[10px] font-bold uppercase text-slate-500 mb-0.5">
                      Availability
                    </label>
                    <input
                      type="text"
                      value={row.availability}
                      onChange={(e) => handleDayFieldChange(dayIdx, 'availability', e.target.value)}
                      placeholder="6:30 PM - 2:30 AM"
                      className="w-full px-2.5 py-1.5 border border-slate-200 rounded-lg text-xs focus:ring-1 focus:ring-amber-400 focus:outline-none"
                    />
                  </div>
                  <div className="sm:col-span-1 flex justify-end">
                    <button
                      type="button"
                      onClick={() => handleRemoveDay(dayIdx)}
                      className="p-1.5 text-rose-500 hover:text-rose-700 hover:bg-rose-50 rounded-lg"
                      title="Remove entire day"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {/* Teacher / Module Timing Slots for this Day */}
                <div className="bg-slate-50/80 border border-slate-200/80 rounded-lg p-2.5 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-slate-600 flex items-center gap-1">
                      <Clock className="w-3 h-3 text-amber-600" />
                      Module &amp; Teacher Timings ({slots.length})
                    </span>
                    <button
                      type="button"
                      onClick={() => handleAddSlot(dayIdx)}
                      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-bold bg-amber-100 hover:bg-amber-200 text-amber-950 border border-amber-300 transition-colors"
                    >
                      <Plus className="w-3 h-3" />
                      Add Module / Teacher Timing
                    </button>
                  </div>

                  <div className="space-y-1.5">
                    {slots.map((slot, slotIdx) => (
                      <div
                        key={slotIdx}
                        className="grid grid-cols-1 sm:grid-cols-12 gap-1.5 items-center bg-white p-2 rounded-lg border border-slate-200/80"
                      >
                        <div className="sm:col-span-4">
                          <input
                            type="text"
                            value={slot.topics}
                            onChange={(e) => handleSlotChange(dayIdx, slotIdx, 'topics', e.target.value)}
                            placeholder="Module / Topic (e.g. Chem & Phys)"
                            className="w-full px-2 py-1 border border-slate-200 rounded text-[11px] font-medium focus:ring-1 focus:ring-amber-400 focus:outline-none"
                          />
                        </div>
                        <div className="sm:col-span-2">
                          <input
                            type="text"
                            value={slot.teacher || ''}
                            onChange={(e) => handleSlotChange(dayIdx, slotIdx, 'teacher', e.target.value)}
                            placeholder="Teacher (Opt)"
                            className="w-full px-2 py-1 border border-slate-200 rounded text-[11px] focus:ring-1 focus:ring-amber-400 focus:outline-none"
                          />
                        </div>
                        <div className="sm:col-span-3">
                          <input
                            type="text"
                            value={slot.us_time}
                            onChange={(e) => handleSlotChange(dayIdx, slotIdx, 'us_time', e.target.value)}
                            placeholder="US Time (e.g. 11:00 AM CST)"
                            className="w-full px-2 py-1 border border-slate-200 rounded text-[11px] font-mono focus:ring-1 focus:ring-amber-400 focus:outline-none"
                          />
                        </div>
                        <div className="sm:col-span-2">
                          <input
                            type="text"
                            value={slot.indian_time}
                            onChange={(e) => handleSlotChange(dayIdx, slotIdx, 'indian_time', e.target.value)}
                            placeholder="IST (e.g. 10:30 PM)"
                            className="w-full px-2 py-1 border border-slate-200 rounded text-[11px] font-mono focus:ring-1 focus:ring-amber-400 focus:outline-none"
                          />
                        </div>
                        <div className="sm:col-span-1 flex justify-end">
                          {slots.length > 1 && (
                            <button
                              type="button"
                              onClick={() => handleRemoveSlot(dayIdx, slotIdx)}
                              className="p-1 text-rose-500 hover:text-rose-700 hover:bg-rose-50 rounded"
                              title="Remove timing slot"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

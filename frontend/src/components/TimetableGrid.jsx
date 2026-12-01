import React, { useMemo, useState } from 'react';
import { Lock, Unlock, GripVertical, Clock, GraduationCap, BookOpen, CheckCircle2 } from 'lucide-react';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
const ROMAN = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X'];

function getSessionTheme(type, isLocked) {
  const base =
    type === 'practical'
      ? 'bg-emerald-50/90 border-l-4 border-l-emerald-600 border-emerald-200 text-emerald-950'
      : type === 'elective'
      ? 'bg-violet-50/90 border-l-4 border-l-violet-600 border-violet-200 text-violet-950'
      : 'bg-blue-50/85 border-l-4 border-l-blue-600 border-blue-200 text-slate-900';
  return `${base} ${isLocked ? 'ring-2 ring-amber-400/90 shadow-sm' : ''}`;
}

export default function TimetableGrid({
  sessions = [],
  shifts = [],
  days = DAYS,
  onSessionClick,
  onDropSession,
  onToggleLock,
  allowDrag = true,
  headerInfo = null,
  showSummaryTable = true,
}) {
  const [dragOverKey, setDragOverKey] = useState(null);
  const [mobileDay, setMobileDay] = useState('ALL');

  const rows = useMemo(() => {
    const rowMap = new Map();
    for (const sh of shifts) {
      for (const ps of sh.period_slots || []) {
        const key = `${ps.start_time}-${ps.end_time}-${ps.is_break ? 'B' : ps.period_number}`;
        if (!rowMap.has(key)) {
          rowMap.set(key, {
            key,
            shift_id: sh.id,
            shift_name: sh.name,
            period_number: ps.period_number,
            start_time: ps.start_time,
            end_time: ps.end_time,
            is_break: !!ps.is_break,
            label: ps.label || (ps.is_break ? 'Break' : `Period ${ps.period_number}`),
          });
        }
      }
    }

    if (rowMap.size === 0) {
      for (const s of sessions) {
        const key = `${s.start_time}-${s.end_time}-${s.period_number}`;
        if (!rowMap.has(key)) {
          rowMap.set(key, {
            key,
            shift_id: s.shift_id,
            period_number: s.period_number,
            start_time: s.start_time,
            end_time: s.end_time,
            is_break: false,
            label: `Period ${s.period_number}`,
          });
        }
      }
    }

    return Array.from(rowMap.values()).sort((a, b) => {
      if (a.start_time !== b.start_time) return a.start_time.localeCompare(b.start_time);
      return a.period_number - b.period_number;
    });
  }, [shifts, sessions]);

  const visibleDays = mobileDay === 'ALL' ? days : days.filter((d) => d === mobileDay);

  // Compute rowSpan merging & cell assignments for authentic college table layout
  const cellLayout = useMemo(() => {
    const covered = new Set(); // `${day}::${rIdx}`
    const cellData = new Map(); // `${day}::${rIdx}` -> { rowSpan, items }

    const sessionsAtStart = (day, row) => {
      if (row.is_break) return [];
      return sessions.filter((s) => {
        if (s.day !== day) return false;
        if (s.shift_id && row.shift_id && s.shift_id !== row.shift_id) return false;
        return Number(s.period_number) === Number(row.period_number);
      });
    };

    const sessionsCoveringRow = (day, row) => {
      if (row.is_break) return [];
      return sessions.filter((s) => {
        if (s.day !== day) return false;
        if (s.shift_id && row.shift_id && s.shift_id !== row.shift_id) return false;
        const sp = Number(s.period_number);
        const dur = Number(s.duration_periods || 1);
        return row.period_number >= sp && row.period_number < sp + dur;
      });
    };

    for (const day of days) {
      for (let rIdx = 0; rIdx < rows.length; rIdx++) {
        const row = rows[rIdx];
        if (row.is_break) continue;
        const cellKey = `${day}::${rIdx}`;
        if (covered.has(cellKey)) continue;

        const starters = sessionsAtStart(day, row);
        if (starters.length > 0) {
          const durations = new Set(starters.map((s) => Number(s.duration_periods || 1)));
          const singleDur = durations.size === 1 ? Array.from(durations)[0] : 1;

          let canSpan = singleDur > 1 && rIdx + singleDur <= rows.length;
          if (canSpan) {
            for (let offset = 1; offset < singleDur; offset++) {
              const nextRow = rows[rIdx + offset];
              if (!nextRow || nextRow.is_break || nextRow.shift_id !== row.shift_id) {
                canSpan = false;
                break;
              }
              if (nextRow.period_number !== row.period_number + offset) {
                canSpan = false;
                break;
              }
              if (sessionsAtStart(day, nextRow).length > 0) {
                canSpan = false;
                break;
              }
            }
          }

          const span = canSpan ? singleDur : 1;
          if (span > 1) {
            for (let offset = 1; offset < span; offset++) {
              covered.add(`${day}::${rIdx + offset}`);
            }
          }
          cellData.set(cellKey, {
            rowSpan: span,
            items: span > 1 ? starters : sessionsCoveringRow(day, row),
          });
        } else {
          cellData.set(cellKey, {
            rowSpan: 1,
            items: sessionsCoveringRow(day, row),
          });
        }
      }
    }
    return { covered, cellData };
  }, [days, rows, sessions]);

  // Subject allocation legend summary for college footer table
  const subjectSummary = useMemo(() => {
    const map = new Map();
    for (const s of sessions) {
      const key = `${s.subject_code}::${s.session_type}`;
      if (!map.has(key)) {
        map.set(key, {
          subject_code: s.subject_code,
          subject_name: s.subject_name,
          session_type: s.session_type,
          teachers: new Set(s.teacher_names || []),
          rooms: new Set([s.room_code || s.room_name].filter(Boolean)),
          sessionsCount: 0,
          totalPeriods: 0,
        });
      }
      const entry = map.get(key);
      (s.teacher_names || []).forEach((tn) => entry.teachers.add(tn));
      if (s.room_code || s.room_name) entry.rooms.add(s.room_code || s.room_name);
      entry.sessionsCount += 1;
      entry.totalPeriods += Number(s.duration_periods || 1);
    }
    return Array.from(map.values()).sort((a, b) => a.subject_code.localeCompare(b.subject_code));
  }, [sessions]);

  const handleDragStart = (e, session) => {
    if (!allowDrag) return;
    e.dataTransfer.setData('text/plain', session.id);
    e.dataTransfer.effectAllowed = 'move';
  };

  const handleDrop = (e, day, row, cellKey) => {
    e.preventDefault();
    setDragOverKey(null);
    if (!allowDrag || row.is_break || !onDropSession) return;
    const sessionId = e.dataTransfer.getData('text/plain');
    if (sessionId) {
      onDropSession(sessionId, {
        day,
        period_number: row.period_number,
        shift_id: row.shift_id,
      });
    }
  };

  return (
    <div className="college-timetable-sheet bg-white rounded-2xl border border-slate-300/90 shadow-md overflow-hidden transition-all animate-fadeInUp">
      {/* Official College Header Masthead */}
      <div className="bg-gradient-to-r from-slate-900 via-navy-900 to-slate-900 text-white px-5 py-4 border-b border-slate-700">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-white/10 border border-white/15 shrink-0">
              <GraduationCap className="w-6 h-6 text-blue-300" />
            </div>
            <div>
              <div className="text-[11px] uppercase tracking-widest text-blue-300 font-semibold">
                {headerInfo?.department || 'Department of Artificial Intelligence & Data Science'}
              </div>
              <h2 className="text-base sm:text-lg font-bold tracking-tight text-white">
                {headerInfo?.title || 'Official Academic Timetable'}
              </h2>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            {headerInfo?.scopeLabel && (
              <span className="px-3 py-1 rounded-lg bg-white/10 border border-white/15 font-semibold text-white">
                {headerInfo.scopeLabel}
              </span>
            )}
            {headerInfo?.shiftLabel && (
              <span className="px-3 py-1 rounded-lg bg-blue-500/20 border border-blue-400/30 text-blue-100">
                {headerInfo.shiftLabel}
              </span>
            )}
            {headerInfo?.solverStatus && (
              <span className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-emerald-500/20 border border-emerald-400/30 text-emerald-200 font-semibold">
                <CheckCircle2 className="w-3.5 h-3.5" />
                {headerInfo.solverStatus}
                {headerInfo.score !== undefined ? ` (${headerInfo.score}/100)` : ''}
              </span>
            )}
          </div>
        </div>

        {(headerInfo?.subtitle || headerInfo?.generatedAt) && (
          <div className="mt-2.5 pt-2.5 border-t border-white/10 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-300">
            <span>{headerInfo.subtitle}</span>
            {headerInfo.generatedAt && <span>Effective / Generated: {headerInfo.generatedAt}</span>}
          </div>
        )}
      </div>

      {/* Legend & Mobile Day Filter */}
      <div className="px-4 py-2.5 border-b border-slate-200 bg-slate-50/90 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex flex-wrap items-center gap-3 sm:gap-4">
          <span className="font-semibold text-slate-700">Format Key:</span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-sm bg-blue-100 border-l-2 border-l-blue-600 border border-blue-300" /> Theory Lecture
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-sm bg-emerald-100 border-l-2 border-l-emerald-600 border border-emerald-300" /> Practical / Lab
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-sm bg-violet-100 border-l-2 border-l-violet-600 border border-violet-300" /> Elective Track
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3 h-3 rounded-sm bg-amber-100 border border-amber-300" /> Recess / Break
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Lock className="w-3 h-3 text-amber-600" /> Locked
          </span>
        </div>

        {/* Mobile Day Picker */}
        <div className="flex md:hidden items-center gap-1 overflow-x-auto pb-0.5 no-print">
          <button
            type="button"
            onClick={() => setMobileDay('ALL')}
            className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition ${
              mobileDay === 'ALL' ? 'bg-blue-600 text-white' : 'bg-white border border-slate-300 text-slate-600'
            }`}
          >
            All
          </button>
          {days.map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setMobileDay(d)}
              className={`px-2 py-1 rounded-md text-[11px] font-semibold transition ${
                mobileDay === d ? 'bg-blue-600 text-white' : 'bg-white border border-slate-300 text-slate-600'
              }`}
            >
              {d.slice(0, 3)}
            </button>
          ))}
        </div>
      </div>

      {/* Main College Timetable Grid */}
      <div className="overflow-x-auto">
        <table className="w-full border-collapse min-w-[880px]">
          <thead>
            <tr className="bg-slate-800 text-white text-xs uppercase tracking-wider">
              <th className="py-3 px-3 text-center w-36 border-r border-b border-slate-600 font-bold">
                Period / Time
              </th>
              {visibleDays.map((d) => (
                <th
                  key={d}
                  className="py-3 px-2 text-center border-r border-b border-slate-600 last:border-r-0 font-bold"
                >
                  {d}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="text-xs">
            {rows.map((row, rIdx) => {
              if (row.is_break) {
                return (
                  <tr key={row.key} className="bg-amber-50/90 border-b border-slate-300">
                    <td className="py-2 px-3 text-center font-semibold text-amber-900 border-r border-slate-300 bg-amber-100/70">
                      <div className="text-[11px] uppercase tracking-wide">{row.label}</div>
                      <div className="text-[10px] font-mono text-amber-800 mt-0.5">
                        {row.start_time} &ndash; {row.end_time}
                      </div>
                    </td>
                    <td
                      colSpan={visibleDays.length}
                      className="py-2 text-center font-bold text-amber-900 tracking-[0.18em] uppercase text-[11px]"
                    >
                      {row.label} &bull; {row.start_time} &ndash; {row.end_time}
                    </td>
                  </tr>
                );
              }

              const romanLabel = ROMAN[(row.period_number - 1) % ROMAN.length] || row.period_number;

              return (
                <tr key={row.key} className="border-b border-slate-300 last:border-b-0">
                  <td className="py-3 px-2.5 border-r border-slate-300 bg-slate-100/80 text-center align-middle">
                    <div className="inline-flex items-center justify-center px-2 py-0.5 rounded bg-slate-800 text-white font-bold text-[11px]">
                      P{row.period_number} &bull; {romanLabel}
                    </div>
                    <div className="flex items-center justify-center gap-1 text-[11px] font-mono text-slate-600 mt-1.5">
                      <Clock className="w-3 h-3 text-slate-400" />
                      {row.start_time} &ndash; {row.end_time}
                    </div>
                  </td>

                  {visibleDays.map((day) => {
                    const cellKey = `${day}::${rIdx}`;
                    if (cellLayout.covered.has(cellKey)) {
                      return null;
                    }
                    const info = cellLayout.cellData.get(cellKey) || { rowSpan: 1, items: [] };
                    const cellItems = info.items;
                    const isDragOver = dragOverKey === cellKey;

                    return (
                      <td
                        key={day}
                        rowSpan={info.rowSpan}
                        onDragOver={(e) => {
                          e.preventDefault();
                          if (allowDrag && dragOverKey !== cellKey) setDragOverKey(cellKey);
                        }}
                        onDragLeave={() => {
                          if (dragOverKey === cellKey) setDragOverKey(null);
                        }}
                        onDrop={(e) => handleDrop(e, day, row, cellKey)}
                        className={`p-1.5 border-r border-slate-300 last:border-r-0 align-middle transition-colors ${
                          isDragOver ? 'bg-blue-50 ring-2 ring-inset ring-blue-400' : 'bg-white'
                        }`}
                      >
                        {cellItems.length === 0 ? (
                          <div className="h-16 rounded-lg border border-dashed border-slate-200/80 flex items-center justify-center text-[11px] text-slate-300 select-none">
                            &mdash;
                          </div>
                        ) : (
                          <div className="space-y-1.5">
                            {info.rowSpan > 1 && (
                              <div className="text-[10px] font-bold uppercase tracking-wider text-emerald-700 bg-emerald-100/80 border border-emerald-200 rounded px-2 py-0.5 text-center">
                                {info.rowSpan}-Period Continuous Session ({cellItems[0].start_time} &ndash; {cellItems[0].end_time})
                              </div>
                            )}
                            {cellItems.map((s) => (
                              <div
                                key={`${s.id}-${row.period_number}`}
                                draggable={allowDrag && !s.is_locked}
                                onDragStart={(e) => handleDragStart(e, s)}
                                onClick={() => onSessionClick && onSessionClick(s)}
                                className={`group p-2 rounded-lg border cursor-pointer transition-all duration-150 hover:shadow-md hover:-translate-y-0.5 ${getSessionTheme(
                                  s.session_type,
                                  s.is_locked
                                )}`}
                              >
                                <div className="flex items-start justify-between gap-1">
                                  <div className="min-w-0">
                                    <div className="flex items-center gap-1.5 flex-wrap">
                                      <span className="font-mono font-bold text-[10px] px-1.5 py-0.5 rounded bg-white/80 border border-black/10">
                                        {s.subject_code}
                                      </span>
                                      {s.batch_name && (
                                        <span className="font-bold text-[10px] px-1.5 py-0.5 rounded bg-emerald-700 text-white">
                                          {s.batch_name}
                                        </span>
                                      )}
                                      <span className="text-[9px] uppercase font-bold tracking-wide opacity-70">
                                        {s.session_type}
                                      </span>
                                    </div>
                                    <div className="font-semibold text-[11px] leading-snug mt-1 text-slate-900">
                                      {s.subject_name}
                                    </div>
                                  </div>

                                  <div className="flex items-center gap-0.5 shrink-0">
                                    {allowDrag && !s.is_locked && (
                                      <GripVertical className="w-3.5 h-3.5 text-slate-400 opacity-0 group-hover:opacity-100 transition-opacity" />
                                    )}
                                    {onToggleLock && (
                                      <button
                                        type="button"
                                        onClick={(e) => {
                                          e.stopPropagation();
                                          onToggleLock(s);
                                        }}
                                        title={s.is_locked ? 'Unlock session' : 'Lock session'}
                                        className="p-1 rounded-md hover:bg-white/80 transition"
                                      >
                                        {s.is_locked ? (
                                          <Lock className="w-3 h-3 text-amber-600" />
                                        ) : (
                                          <Unlock className="w-3 h-3 text-slate-400 group-hover:text-slate-600" />
                                        )}
                                      </button>
                                    )}
                                  </div>
                                </div>

                                <div className="text-[11px] text-slate-700 mt-1 truncate font-medium">
                                  {(s.teacher_names || []).join(', ')}
                                </div>

                                <div className="flex items-center justify-between text-[10px] mt-1.5 pt-1 border-t border-black/10 text-slate-700">
                                  <span className="font-semibold">{s.division_name}</span>
                                  <span className="font-mono font-bold px-1.5 py-0.5 rounded bg-white/75">
                                    {s.room_code || s.room_name}
                                  </span>
                                </div>
                              </div>
                            ))}
                          </div>
                        )}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* College Format Course & Faculty Summary Table */}
      {showSummaryTable && subjectSummary.length > 0 && (
        <div className="border-t border-slate-300 bg-slate-50/70 p-4">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-700 mb-2.5">
            <BookOpen className="w-3.5 h-3.5 text-blue-600" />
            Course &amp; Faculty Summary ({subjectSummary.length} Courses)
          </div>
          <div className="overflow-x-auto rounded-lg border border-slate-300 bg-white">
            <table className="w-full text-xs border-collapse">
              <thead className="bg-slate-100 text-slate-700 border-b border-slate-300">
                <tr>
                  <th className="py-2 px-3 text-left font-semibold border-r border-slate-200">Code</th>
                  <th className="py-2 px-3 text-left font-semibold border-r border-slate-200">Subject Name</th>
                  <th className="py-2 px-3 text-left font-semibold border-r border-slate-200">Type</th>
                  <th className="py-2 px-3 text-left font-semibold border-r border-slate-200">Faculty Assigned</th>
                  <th className="py-2 px-3 text-left font-semibold border-r border-slate-200">Room / Lab</th>
                  <th className="py-2 px-3 text-center font-semibold">Periods / Wk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {subjectSummary.map((row) => (
                  <tr key={`${row.subject_code}-${row.session_type}`} className="hover:bg-slate-50">
                    <td className="py-1.5 px-3 font-mono font-semibold border-r border-slate-200">{row.subject_code}</td>
                    <td className="py-1.5 px-3 font-medium border-r border-slate-200">{row.subject_name}</td>
                    <td className="py-1.5 px-3 capitalize border-r border-slate-200">{row.session_type}</td>
                    <td className="py-1.5 px-3 border-r border-slate-200">{Array.from(row.teachers).join(', ')}</td>
                    <td className="py-1.5 px-3 font-mono border-r border-slate-200">{Array.from(row.rooms).join(', ')}</td>
                    <td className="py-1.5 px-3 text-center font-semibold">{row.totalPeriods}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

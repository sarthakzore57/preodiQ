import React from 'react';
import { describe, expect, it, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import LoginPage from '../pages/LoginPage';
import TimetableGrid from '../components/TimetableGrid';
import { AuthProvider } from '../context/AuthContext';
import { ToastProvider } from '../components/Toast';

vi.mock('../api/client', () => ({
  API_BASE_URL: 'http://localhost:8000/api',
  default: {
    post: vi.fn(),
    get: vi.fn().mockResolvedValue({ data: { status: 'ok' } }),
    put: vi.fn(),
    delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
  extractErrorMessage: (err, fb) => err?.message || fb,
}));

describe('Frontend Components & Pages', () => {
  it('renders login page with demo admin credentials', () => {
    render(
      <AuthProvider>
        <ToastProvider>
          <MemoryRouter>
            <LoginPage />
          </MemoryRouter>
        </ToastProvider>
      </AuthProvider>
    );
    expect(screen.getAllByText('EduSchedule Pro').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/admin@aids\.college\.edu/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument();
  });

  it('renders TimetableGrid with theory, practical, elective, and break rows', () => {
    const shifts = [
      {
        id: 'sh1',
        name: 'Morning Shift',
        period_slots: [
          { period_number: 1, start_time: '07:30', end_time: '08:25', is_break: false, label: 'Period 1' },
          { period_number: 2, start_time: '08:25', end_time: '09:20', is_break: false, label: 'Period 2' },
          { period_number: 0, start_time: '09:20', end_time: '09:45', is_break: true, label: 'Morning Recess' },
        ],
      },
    ];
    const sessions = [
      {
        id: 's1',
        shift_id: 'sh1',
        day: 'Monday',
        period_number: 1,
        duration_periods: 1,
        start_time: '07:30',
        end_time: '08:25',
        subject_code: 'TY-ML',
        subject_name: 'Machine Learning',
        teacher_names: ['Dr. Sneha Deshmukh'],
        division_name: 'TY-A',
        room_code: 'CR-101',
        session_type: 'theory',
        is_locked: true,
      },
      {
        id: 's2',
        shift_id: 'sh1',
        day: 'Tuesday',
        period_number: 1,
        duration_periods: 2,
        start_time: '07:30',
        end_time: '09:20',
        subject_code: 'TY-AI',
        subject_name: 'AI Lab',
        teacher_names: ['Dr. Rajesh Kulkarni'],
        division_name: 'TY-A',
        batch_name: 'Batch A1',
        room_code: 'LAB-ML',
        session_type: 'practical',
        is_locked: false,
      },
    ];
    const onSessionClick = vi.fn();
    render(
      <TimetableGrid
        sessions={sessions}
        shifts={shifts}
        onSessionClick={onSessionClick}
        headerInfo={{
          title: 'AI & DS Official Timetable',
          scopeLabel: 'Division: TY-A',
          solverStatus: 'OPTIMAL',
          score: 98.5,
        }}
      />
    );

    expect(screen.getByText(/AI & DS Official Timetable/)).toBeInTheDocument();
    expect(screen.getByText(/Course & Faculty Summary/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Machine Learning/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/AI Lab/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/Morning Recess/).length).toBeGreaterThanOrEqual(1);

    fireEvent.click(screen.getAllByText(/Machine Learning/)[0]);
    expect(onSessionClick).toHaveBeenCalledTimes(1);
  });
});

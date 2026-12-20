import {
  calendarRange, combineDateAndTime, effectiveStatus, groupSessionsByDay,
  monthMatrix, nextMonday, startOfWeek, toISODate, weekDays,
} from './planner';

describe('planner date helpers', () => {
  test('weeks start on Monday', () => {
    const wednesday = new Date(2030, 0, 9); // 9 Jan 2030 is a Wednesday
    expect(toISODate(startOfWeek(wednesday))).toBe('2030-01-07');
    expect(weekDays(wednesday).map(toISODate)).toEqual([
      '2030-01-07', '2030-01-08', '2030-01-09', '2030-01-10',
      '2030-01-11', '2030-01-12', '2030-01-13',
    ]);
  });

  test('next Monday never returns today when today is Monday', () => {
    const monday = new Date(2030, 0, 7);
    expect(toISODate(nextMonday(monday))).toBe('2030-01-14');
  });

  test('a month grid has six full weeks starting on Monday', () => {
    const grid = monthMatrix(new Date(2030, 0, 15));
    expect(grid).toHaveLength(42);
    expect(toISODate(grid[0])).toBe('2029-12-31');
    expect(grid[0].getDay()).toBe(1);
    expect(grid.some((day) => toISODate(day) === '2030-01-15')).toBe(true);
  });

  test('a date and time combine without timezone drift', () => {
    const result = combineDateAndTime('2030-01-07', '16:30');
    expect(result.getFullYear()).toBe(2030);
    expect(result.getMonth()).toBe(0);
    expect(result.getDate()).toBe(7);
    expect(result.getHours()).toBe(16);
    expect(result.getMinutes()).toBe(30);
  });

  test('sessions are grouped and sorted by start time', () => {
    const sessions = [
      { id: 'b', start_at: '2030-01-07T17:00:00Z', end_at: '2030-01-07T17:30:00Z' },
      { id: 'a', start_at: '2030-01-07T16:00:00Z', end_at: '2030-01-07T16:30:00Z' },
      { id: 'c', start_at: '2030-01-08T16:00:00Z', end_at: '2030-01-08T16:30:00Z' },
    ];
    const grouped = groupSessionsByDay(sessions);
    expect(Object.keys(grouped)).toHaveLength(2);
    expect(grouped[toISODate(new Date('2030-01-07T12:00:00Z'))].map((s) => s.id))
      .toEqual(['a', 'b']);
  });

  test('a past planned session displays as missed', () => {
    const session = {
      status: 'planned',
      start_at: '2020-01-06T16:00:00Z',
      end_at: '2020-01-06T16:30:00Z',
    };
    expect(effectiveStatus(session, new Date('2026-01-01T00:00:00Z'))).toBe('missed');
    expect(effectiveStatus({ ...session, status: 'completed' }, new Date('2026-01-01T00:00:00Z')))
      .toBe('completed');
  });

  test('calendar ranges cover exactly the visible period', () => {
    const anchor = new Date(2030, 0, 9);
    expect(calendarRange('week', anchor)).toEqual({ start: '2030-01-07', end: '2030-01-14' });
    expect(calendarRange('day', anchor)).toEqual({ start: '2030-01-09', end: '2030-01-10' });
    const month = calendarRange('month', anchor);
    expect(month.start).toBe('2029-12-31');
    expect(month.end).toBe('2030-02-11');
  });
});

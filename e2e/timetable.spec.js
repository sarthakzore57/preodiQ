import { test, expect } from '@playwright/test';
import fs from 'fs';

test('Full E2E Admin Workflow: Login -> Seed Demo -> Inspect -> Generate -> Viewers -> Edit/Conflict -> Lock/Regenerate -> Export PDF & Excel', async ({ page }) => {
  // 1. Open application and login as admin
  await page.goto('/login');
  await expect(page.getByText('EduSchedule Pro').first()).toBeVisible();
  await page.getByRole('button', { name: /sign in/i }).click();

  // 2. Dashboard loads with real DB counts
  await expect(page.getByRole('heading', { name: 'Department Dashboard' })).toBeVisible();

  // 3. Load / seed demo data via Dashboard button (or verify seeded)
  await page.getByRole('button', { name: /Load AI & DS Demo Dataset/i }).click();
  await expect(page.getByText(/AI & DS demo data seeded/i)).toBeVisible({ timeout: 60000 });

  // 4. View Academic Structure, Subjects, Teachers, Classrooms & Labs, Shifts, Electives
  await page.getByRole('link', { name: 'Academic Structure' }).click();
  await expect(page.getByRole('cell', { name: 'First Year', exact: true })).toBeVisible();
  await expect(page.getByRole('cell', { name: 'FY-A', exact: true })).toBeVisible();
  await expect(page.getByRole('cell', { name: 'BE-B', exact: true })).toBeVisible();

  await page.getByRole('link', { name: 'Subjects' }).click();
  await expect(page.getByRole('cell', { name: 'Machine Learning', exact: true })).toBeVisible();

  await page.getByRole('link', { name: 'Teachers' }).click();
  await expect(page.getByRole('cell', { name: 'Dr. Rajesh Kulkarni', exact: true })).toBeVisible();

  await page.getByRole('link', { name: 'Classrooms' }).click();
  await expect(page.getByRole('cell', { name: 'CR-101', exact: true })).toBeVisible();

  await page.getByRole('link', { name: 'Laboratories' }).click();
  await expect(page.getByRole('cell', { name: 'LAB-ML', exact: true })).toBeVisible();

  await page.getByRole('link', { name: 'Shifts' }).click();
  await expect(page.getByRole('heading', { name: /Morning Shift/i })).toBeVisible();
  await expect(page.getByRole('heading', { name: /Afternoon Shift/i })).toBeVisible();

  await page.getByRole('link', { name: 'Electives' }).click();
  await expect(page.getByRole('heading', { name: /TY Professional Elective/i })).toBeVisible();

  // 5. Run feasibility checker and generate complete department timetable
  await page.getByRole('link', { name: 'Generate Timetable' }).click();
  await page.getByRole('button', { name: /Run Feasibility Checker/i }).click();
  await expect(page.getByText(/Feasibility check passed for/i)).toBeVisible();

  await page.getByRole('button', { name: /Generate Complete Timetable/i }).click();
  await expect(page.getByText(/Independent Validation Passed/i)).toBeVisible({ timeout: 60000 });
  // Verify College Table Format renders immediately on Generate page
  await expect(page.getByText(/Course & Faculty Summary/i)).toBeVisible();

  // 6. Open Timetable Viewer and switch perspectives
  await page.getByRole('link', { name: 'Timetable Viewer' }).click();
  await expect(page.getByRole('heading', { name: /Timetable Viewer/i })).toBeVisible();

  const perspectiveSelect = page.locator('select').nth(1);
  for (const vt of ['year', 'division', 'teacher', 'classroom', 'laboratory', 'batch']) {
    await perspectiveSelect.selectOption(vt);
    await expect(page.locator('table').first()).toBeVisible();
  }
  await perspectiveSelect.selectOption('division');

  // 7. Modify a theory session to collide with another theory session in the same division, verifying conflict detection
  const theoryCards = page.locator('table').first().locator('tbody tr td div[draggable="true"]').filter({ hasText: /THEORY/i });
  await expect(theoryCards.first()).toBeVisible();
  await theoryCards.first().click();
  const targetDay = await page.locator('form select').first().inputValue();
  const targetPeriod = await page.locator('form input[type="number"]').first().inputValue();
  await page.getByRole('button', { name: 'Cancel' }).click();

  // Edit second theory session into the exact same day & period to trigger 409 conflict detection
  await theoryCards.nth(1).click();
  await page.locator('form select').first().selectOption(targetDay);
  await page.locator('form input[type="number"]').first().fill(targetPeriod);
  await page.getByRole('button', { name: 'Save Changes' }).click();
  await expect(page.getByText(/Modification Blocked by Conflict Validator/i)).toBeVisible();
  await page.getByRole('button', { name: 'Cancel' }).click();

  // Lock a session and Regenerate Remaining Timetable
  const firstLockBtn = page.locator('button[title="Lock session"]').first();
  await firstLockBtn.click();
  await expect(page.getByText(/Session updated and validated/i).first()).toBeVisible();

  await page.getByRole('button', { name: /Regenerate Remaining Timetable/i }).click();
  await expect(page.getByText(/Regenerated remaining sessions/i).first()).toBeVisible({ timeout: 60000 });

  // 8. Export PDF & Excel and verify downloaded files
  const [pdfDownload] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', { name: /Export PDF/i }).click(),
  ]);
  const pdfPath = await pdfDownload.path();
  const pdfBytes = fs.readFileSync(pdfPath);
  expect(pdfBytes.slice(0, 4).toString()).toBe('%PDF');

  const [xlsxDownload] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('button', { name: /Export Excel/i }).click(),
  ]);
  const xlsxPath = await xlsxDownload.path();
  const xlsxStat = fs.statSync(xlsxPath);
  expect(xlsxStat.size).toBeGreaterThan(2000);
});

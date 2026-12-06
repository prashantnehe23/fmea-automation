// B-095: the scan queue, running scans, cancel and resume in the UI, on the existing job API.
import { render, screen, waitFor, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

vi.mock('../api', async (importOriginal) => ({
  ...(await importOriginal()),
  previewGithubRepo: vi.fn().mockResolvedValue({ estimate: { exceeds_single_pass: false } }),
  streamGithubScan: vi.fn(),
  watchScan: vi.fn(),
  getScanJob: vi.fn(),
  cancelScan: vi.fn(),
  resumeScan: vi.fn(),
  getActiveScans: vi.fn().mockResolvedValue([]),
  getFindingChanges: vi.fn().mockResolvedValue(null),
}));
import * as api from '../api';
import ScanPage from '../pages/ScanPage';
import ScanJobStrip from '../components/ScanJobStrip';

const hierarchy = [{ id: 'g1', name: 'Big', projects: [{ id: 'p1', name: 'sdk', repoUrl: 'https://github.com/a/b' }] }];
const sel = { portfolioId: 'g1', projectId: 'p1' };
const RESULT = { risks: [{ failure_mode: 'A', rpn: 100, priority: 'High' }], registry_locked: false, new_scenarios: [] };

function page() {
  render(<ScanPage persona="security" sel={sel} scope="project" hierarchy={hierarchy} scanHistory={{}} onScanComplete={() => {}}
                   onUpdateProjectRepo={() => {}} onOpenSettings={() => {}} canDecideFindings />);
}

/** A stream the test feeds by hand: push(event) delivers it, end() closes it. */
function feed() {
  const queue = []; let wake = null; let closed = false;
  const push = (e) => { queue.push(e); wake?.(); };
  const end = () => { closed = true; wake?.(); };
  async function* gen() {
    while (true) {
      if (queue.length) { yield queue.shift(); continue; }
      if (closed) return;
      await new Promise(r => { wake = r; });
    }
  }
  return { push, end, gen };
}

const start = () => userEvent.setup().click(screen.getByRole('button', { name: /Run FMEA Scan/ }));

describe('The scan job strip, B-095', () => {
  it('says queued, then which stage is running', () => {
    const { rerender } = render(<ScanJobStrip job={{ id: 1, phase: 'queued' }} onCancel={() => {}} />);
    expect(screen.getByRole('status')).toHaveTextContent('Queued: waiting for a free scan slot.');
    rerender(<ScanJobStrip job={{ id: 1, phase: 'running', stage: 'saboteur' }} onCancel={() => {}} />);
    expect(screen.getByRole('status')).toHaveTextContent('Running: Scenario brainstorm');
  });

  it('offers Cancel while queued or running, and Resume only for a stopped scan the server says can resume', () => {
    const { rerender } = render(<ScanJobStrip job={{ id: 1, phase: 'running', stage: 'actuary' }} onCancel={() => {}} onResume={() => {}} />);
    expect(screen.getByRole('button', { name: 'Cancel scan' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Resume/ })).not.toBeInTheDocument();
    rerender(<ScanJobStrip job={{ id: 1, phase: 'cancelled', resumable: true }} onCancel={() => {}} onResume={() => {}} />);
    expect(screen.queryByRole('button', { name: 'Cancel scan' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Resume from the finished stages/ })).toBeInTheDocument();
    rerender(<ScanJobStrip job={{ id: 1, phase: 'failed', resumable: false }} onCancel={() => {}} onResume={() => {}} />);
    expect(screen.queryByRole('button', { name: /Resume/ })).not.toBeInTheDocument();
  });

  it('shows nothing without a job', () => {
    const { container } = render(<ScanJobStrip job={null} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe('Starting, cancelling and resuming a scan from the page, B-095', () => {
  beforeEach(() => { vi.clearAllMocks(); api.getActiveScans.mockResolvedValue([]); api.previewGithubRepo.mockResolvedValue({ estimate: { exceeds_single_pass: false } }); });
  afterEach(() => vi.restoreAllMocks());

  it('shows a queued scan as queued and a running scan with its current stage', async () => {
    const s = feed();
    api.streamGithubScan.mockImplementation(() => s.gen());
    page();
    await start();
    await act(async () => s.push({ stage: 'init', job_id: 5 }));
    expect(await screen.findByRole('status', { name: 'Scan job' })).toHaveTextContent('Queued');
    await act(async () => s.push({ stage: 'saboteur', status: 'running' }));
    await waitFor(() => expect(screen.getByRole('status', { name: 'Scan job' })).toHaveTextContent('Running: Scenario brainstorm'));
    await act(async () => { s.push({ stage: 'complete', scan_id: 5, result: RESULT }); s.end(); });
    await waitFor(() => expect(screen.queryByRole('status', { name: 'Scan job' })).not.toBeInTheDocument());
  });

  it('cancels through the cancel route and shows the scan as cancelled', async () => {
    const s = feed();
    api.streamGithubScan.mockImplementation(() => s.gen());
    api.cancelScan.mockResolvedValue({ id: 5, state: 'cancelled' });
    api.getScanJob.mockResolvedValue({ id: 5, state: 'cancelled', resumable: false });
    page();
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: /Run FMEA Scan/ }));
    await act(async () => s.push({ stage: 'init', job_id: 5 }));
    await user.click(await screen.findByRole('button', { name: 'Cancel scan' }));
    expect(api.cancelScan).toHaveBeenCalledWith(5);
    expect(screen.getByRole('status', { name: 'Scan job' })).toHaveTextContent('Cancelling');
    await act(async () => { s.push({ stage: 'error', msg: 'The scan was cancelled.', code: 'cancelled' }); s.end(); });
    await waitFor(() => expect(screen.getByRole('status', { name: 'Scan job' })).toHaveTextContent('This scan was cancelled.'));
  });

  it('shows the API\'s plain message when a cancel is refused, and keeps the scan running', async () => {
    const s = feed();
    api.streamGithubScan.mockImplementation(() => s.gen());
    api.cancelScan.mockRejectedValue(new Error('Not found.'));
    page();
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: /Run FMEA Scan/ }));
    await act(async () => { s.push({ stage: 'init', job_id: 5 }); s.push({ stage: 'saboteur', status: 'running' }); });
    await user.click(await screen.findByRole('button', { name: 'Cancel scan' }));
    await waitFor(() => expect(screen.getByRole('status', { name: 'Scan job' })).toHaveTextContent('Not found.'));
    expect(screen.getByRole('status', { name: 'Scan job' })).toHaveTextContent('Running');
    await act(async () => s.end());
  });

  it('offers Resume for a failed scan the server says is resumable, and follows the resumed job to its result', async () => {
    const s = feed();
    api.streamGithubScan.mockImplementation(() => s.gen());
    api.getScanJob.mockResolvedValue({ id: 5, state: 'failed', resumable: true });
    api.resumeScan.mockResolvedValue({ id: 5 });
    const resumed = feed();
    api.watchScan.mockImplementation(() => resumed.gen());
    page();
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: /Run FMEA Scan/ }));
    await act(async () => { s.push({ stage: 'init', job_id: 5 }); s.push({ stage: 'error', msg: 'The scan stopped.', code: 'provider_error' }); s.end(); });
    await user.click(await screen.findByRole('button', { name: /Resume from the finished stages/ }));
    expect(api.resumeScan).toHaveBeenCalledWith(5);
    expect(api.watchScan).toHaveBeenCalledWith(5);
    await act(async () => { resumed.push({ stage: 'complete', scan_id: 5, result: RESULT }); resumed.end(); });
    await waitFor(() => expect(screen.queryByRole('status', { name: 'Scan job' })).not.toBeInTheDocument());
  });

  it('shows a plain message when the queue is full', async () => {
    api.streamGithubScan.mockImplementation(async function* () { throw new Error('The scan queue is full; try again when one has finished.'); });
    page();
    await start();
    expect(await screen.findByText(/The scan queue is full; try again when one has finished\./)).toBeInTheDocument();
    expect(screen.queryByText(/HTTP 429/)).not.toBeInTheDocument();
  });
});

describe('Reloading the page during a scan, B-095', () => {
  beforeEach(() => { vi.clearAllMocks(); api.getActiveScans.mockResolvedValue([]); });

  it('reattaches to the project\'s running scan, shows its stage, and shows the result when it finishes', async () => {
    api.getActiveScans.mockResolvedValue([{ id: 9, state: 'running', stage: 'actuary' }]);
    const s = feed();
    api.watchScan.mockImplementation(() => s.gen());
    page();
    await waitFor(() => expect(api.watchScan).toHaveBeenCalledWith(9));
    expect(await screen.findByRole('status', { name: 'Scan job' })).toHaveTextContent('Running: Risk scoring');
    expect(api.getActiveScans).toHaveBeenCalledWith('p1');
    await act(async () => { s.push({ stage: 'complete', scan_id: 9, result: RESULT }); s.end(); });
    await waitFor(() => expect(screen.queryByRole('status', { name: 'Scan job' })).not.toBeInTheDocument());
    expect(screen.getByText(/Fresh analysis via LLM/)).toBeInTheDocument();
  });

  it('shows a queued scan as queued after a reload and follows it until it runs', async () => {
    api.getActiveScans.mockResolvedValue([{ id: 11, state: 'queued', stage: '' }]);
    const s = feed();
    api.watchScan.mockImplementation(() => s.gen());
    page();
    expect(await screen.findByRole('status', { name: 'Scan job' })).toHaveTextContent('Queued');
    await waitFor(() => expect(api.watchScan).toHaveBeenCalledWith(11));
    await act(async () => s.push({ stage: 'saboteur', status: 'running' }));
    await waitFor(() => expect(screen.getByRole('status', { name: 'Scan job' })).toHaveTextContent('Running: Scenario brainstorm'));
    await act(async () => s.end());
  });

  it('offers Resume for the latest scan when it was cancelled and can be resumed, and not when it cannot', async () => {
    api.getActiveScans.mockResolvedValue([{ id: 12, state: 'cancelled', stage: 'sre', resumable: true }]);
    api.resumeScan.mockResolvedValue({ id: 12 });
    const s = feed();
    api.watchScan.mockImplementation(() => s.gen());
    page();
    const user = userEvent.setup();
    await user.click(await screen.findByRole('button', { name: /Resume from the finished stages/ }));
    expect(api.resumeScan).toHaveBeenCalledWith(12);
    await act(async () => { s.push({ stage: 'complete', scan_id: 12, result: RESULT }); s.end(); });
    await waitFor(() => expect(screen.queryByRole('status', { name: 'Scan job' })).not.toBeInTheDocument());
  });

  it('says a failed scan did not finish and offers no Resume when nothing can be resumed', async () => {
    api.getActiveScans.mockResolvedValue([{ id: 13, state: 'failed', stage: '', resumable: false }]);
    page();
    expect(await screen.findByRole('status', { name: 'Scan job' })).toHaveTextContent('This scan did not finish.');
    expect(screen.queryByRole('button', { name: /Resume/ })).not.toBeInTheDocument();
  });

  it('does nothing when the project has no scan to find', async () => {
    page();
    await waitFor(() => expect(api.getActiveScans).toHaveBeenCalledWith('p1'));
    expect(api.watchScan).not.toHaveBeenCalled();
    expect(screen.queryByRole('status', { name: 'Scan job' })).not.toBeInTheDocument();
  });
});

describe('The API layer, B-095', () => {
  it('turns a 429 into its plain message and cancel/resume refusals into theirs', async () => {
    const real = await vi.importActual('../api');
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({ ok: false, status: 429, text: async () => JSON.stringify({ detail: 'The scan queue is full; try again when one has finished.' }) })
      .mockResolvedValueOnce({ ok: false, status: 404, json: async () => ({ detail: 'Not found.' }) })
      .mockResolvedValueOnce({ ok: false, status: 409, json: async () => ({ detail: 'This scan cannot be resumed: only a failed or cancelled scan whose finished stages are still kept can. Start it again.' }) });
    vi.stubGlobal('fetch', fetchMock);
    await expect((async () => { for await (const _ of real.streamScan('x')) { /* never */ } })()).rejects.toThrow(/^The scan queue is full; try again when one has finished\.$/);
    await expect(real.cancelScan(5)).rejects.toThrow('Not found.');
    await expect(real.resumeScan(5)).rejects.toThrow(/cannot be resumed/);
    vi.unstubAllGlobals();
  });
});

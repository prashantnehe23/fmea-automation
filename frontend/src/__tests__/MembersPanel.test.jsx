// B-096: the project's members panel, on the B-064 members API and the member-candidates search.
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('../api', async (importOriginal) => ({
  ...(await importOriginal()),
  listMembers: vi.fn(),
  putMember: vi.fn(),
  deleteMember: vi.fn(),
  searchMemberCandidates: vi.fn(),
  getActiveScans: vi.fn().mockResolvedValue([]),
  getFindingChanges: vi.fn().mockResolvedValue(null),
}));
import * as api from '../api';
import MembersPanel from '../components/MembersPanel';
import ScanPage from '../pages/ScanPage';

const MEMBERS = [
  { user_id: 1, username: 'olga', display_name: 'Olga O', role: 'owner' },
  { user_id: 2, username: 'alice', display_name: 'Alice A', role: 'member' },
  { user_id: 3, username: 'vic', display_name: 'Vic V', role: 'viewer' },
];
const owner = { id: 1, role: 'developer' };

beforeEach(() => {
  vi.clearAllMocks();
  api.listMembers.mockResolvedValue(MEMBERS);
  api.putMember.mockResolvedValue({});
  api.deleteMember.mockResolvedValue({ removed: true });
  api.searchMemberCandidates.mockResolvedValue([]);
});

const shown = async (user) => { render(<MembersPanel projectId={4} currentUser={user} />); await screen.findByText('olga'); };

describe('Seeing and managing the members of a project, B-096', () => {
  it('shows every member with their project role', async () => {
    await shown(owner);
    const row = screen.getByText('alice').closest('tr');
    expect(within(row).getByDisplayValue('member')).toBeInTheDocument();
    expect(api.listMembers).toHaveBeenCalledWith(4);
  });

  it('lets an owner change a role', async () => {
    await shown(owner);
    await userEvent.setup().selectOptions(within(screen.getByText('alice').closest('tr')).getByRole('combobox'), 'viewer');
    expect(api.putMember).toHaveBeenCalledWith(4, 2, 'viewer');
  });

  it('lets an owner remove a member', async () => {
    await shown(owner);
    await userEvent.setup().click(within(screen.getByText('vic').closest('tr')).getByRole('button', { name: /Remove/ }));
    expect(api.deleteMember).toHaveBeenCalledWith(4, 3);
    await waitFor(() => expect(api.listMembers).toHaveBeenCalledTimes(2));
  });

  it('lets an owner find a user by username and add them, leaving out people who are already members', async () => {
    api.searchMemberCandidates.mockResolvedValue([{ id: 2, username: 'alice', display_name: 'Alice A' }, { id: 9, username: 'alan', display_name: 'Alan K' }]);
    await shown(owner);
    const user = userEvent.setup();
    await user.type(screen.getByRole('searchbox', { name: /Find a user/ }), 'al');
    await waitFor(() => expect(api.searchMemberCandidates).toHaveBeenCalledWith(4, 'al'));
    const found = await screen.findByText('alan');
    expect(screen.getAllByText('alice')).toHaveLength(1);                         // only the member row, not offered again
    await user.click(within(found.closest('li')).getByRole('button', { name: /Add/ }));
    expect(api.putMember).toHaveBeenCalledWith(4, 9, 'member');
  });

  it('does not search for fewer than two characters', async () => {
    await shown(owner);
    await userEvent.setup().type(screen.getByRole('searchbox', { name: /Find a user/ }), 'a');
    expect(api.searchMemberCandidates).not.toHaveBeenCalled();
    expect(screen.getByText(/at least 2 characters/)).toBeInTheDocument();
  });

  it('shows an administrator who is not a member the controls too', async () => {
    await shown({ id: 99, role: 'admin' });
    expect(screen.getByRole('searchbox', { name: /Find a user/ })).toBeInTheDocument();
    expect(screen.getAllByRole('combobox').length).toBe(4);               // a role for each of the three members and one for a new member
  });

  it('shows a member or a viewer the list and no controls', async () => {
    for (const id of [2, 3]) {
      const { unmount } = render(<MembersPanel projectId={4} currentUser={{ id, role: 'developer' }} />);
      await screen.findByText('olga');
      expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
      expect(screen.queryByRole('button')).not.toBeInTheDocument();
      expect(screen.queryByRole('searchbox')).not.toBeInTheDocument();
      expect(screen.getByText('alice')).toBeInTheDocument();
      unmount();
    }
  });

  it('shows the API\'s plain message when a change is refused, and keeps the list as it was', async () => {
    api.putMember.mockRejectedValue(new Error('A project needs at least one owner. Make someone else an owner first, or ask an administrator.'));
    await shown(owner);
    await userEvent.setup().selectOptions(within(screen.getByText('olga').closest('tr')).getByRole('combobox'), 'member');
    expect(await screen.findByRole('alert')).toHaveTextContent('A project needs at least one owner.');
    expect(within(screen.getByText('olga').closest('tr')).getByDisplayValue('owner')).toBeInTheDocument();
  });

  it('shows the message when removing is refused', async () => {
    api.deleteMember.mockRejectedValue(new Error('Only an owner of this project can do this.'));
    await shown(owner);
    await userEvent.setup().click(within(screen.getByText('vic').closest('tr')).getByRole('button', { name: /Remove/ }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Only an owner of this project can do this.');
  });
});

describe('The API client for members, B-096', () => {
  it('uses the members routes and throws the plain message of a refusal', async () => {
    const real = await vi.importActual('../api');
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({ ok: true, status: 200, json: async () => MEMBERS })
      .mockResolvedValueOnce({ ok: true, status: 200, json: async () => ({}) })
      .mockResolvedValueOnce({ ok: true, status: 200, json: async () => ({ removed: true }) })
      .mockResolvedValueOnce({ ok: true, status: 200, json: async () => [] })
      .mockResolvedValueOnce({ ok: false, status: 403, json: async () => ({ detail: 'Only an owner of this project can do this.' }) });
    vi.stubGlobal('fetch', fetchMock);
    await real.listMembers(4);
    await real.putMember(4, 2, 'viewer');
    await real.deleteMember(4, 3);
    await real.searchMemberCandidates(4, 'a b');
    await expect(real.putMember(4, 2, 'owner')).rejects.toThrow(/^Only an owner of this project can do this\.$/);
    const calls = fetchMock.mock.calls.map(([u, o]) => `${o?.method ?? 'GET'} ${u}`);
    expect(calls[0]).toMatch(/^GET .*\/api\/projects\/4\/members$/);
    expect(calls[1]).toMatch(/^PUT .*\/api\/projects\/4\/members\/2$/);
    expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({ role: 'viewer' });
    expect(calls[2]).toMatch(/^DELETE .*\/api\/projects\/4\/members\/3$/);
    expect(calls[3]).toMatch(/^GET .*\/api\/projects\/4\/member-candidates\?q=a%20b$/);
    vi.unstubAllGlobals();
  });
});

describe('The panel on the project page, B-096', () => {
  const hierarchy = [{ id: 'g1', name: 'Big', projects: [{ id: 4, name: 'sdk', repoUrl: 'https://github.com/a/b' }] }];
  const page = (currentUser) => render(<ScanPage persona="security" sel={{ portfolioId: 'g1', projectId: 4 }} scope="project" hierarchy={hierarchy}
                                                  scanHistory={{}} onScanComplete={() => {}} onUpdateProjectRepo={() => {}} onOpenSettings={() => {}}
                                                  canDecideFindings currentUser={currentUser} />);

  it('shows the members of the selected project', async () => {
    page(owner);
    expect(await screen.findByRole('region', { name: 'Project members' })).toBeInTheDocument();
    expect(api.listMembers).toHaveBeenCalledWith(4);
  });

  it('shows no panel before the signed-in user is known', () => {
    page(undefined);
    expect(screen.queryByRole('region', { name: 'Project members' })).not.toBeInTheDocument();
  });
});

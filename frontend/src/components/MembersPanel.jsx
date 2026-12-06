// B-096: who belongs to a project and with which role. Everyone on the project sees the list; owners and administrators change it.
import { useEffect, useState } from 'react';
import { listMembers, putMember, deleteMember, searchMemberCandidates } from '../api';

const ROLES = ['viewer', 'member', 'owner'];
const MIN_QUERY = 2;

export default function MembersPanel({ projectId, currentUser }) {
  const [members, setMembers] = useState(null);
  const [error, setError] = useState('');
  const [query, setQuery] = useState('');
  const [found, setFound] = useState([]);
  const [newRole, setNewRole] = useState('member');

  const load = () => listMembers(projectId).then(setMembers).catch(e => setError(e.message ?? String(e)));
  useEffect(() => { setMembers(null); setError(''); load(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [projectId]);

  const canManage = Boolean(currentUser) && (currentUser.role === 'admin' || members?.some(m => m.user_id === currentUser.id && m.role === 'owner'));

  useEffect(() => {
    const q = query.trim();
    if (!canManage || q.length < MIN_QUERY) { setFound([]); return undefined; }
    let live = true;
    searchMemberCandidates(projectId, q).then(rows => live && setFound(rows)).catch(e => live && setError(e.message ?? String(e)));
    return () => { live = false; };
  }, [query, canManage, projectId]);

  const run = async (action) => {
    setError('');
    try { await action(); await load(); } catch (e) { setError(e.message ?? String(e)); await load(); }
  };

  if (!members) return error ? <p role="alert" className="text-xs text-red-700">{error}</p> : null;
  const already = new Set(members.map(m => m.user_id));
  const offered = found.filter(u => !already.has(u.id));

  return (
    <section aria-label="Project members" className="mt-6 p-4 rounded-2xl border border-gray-100 bg-white shadow-sm space-y-3">
      <h3 className="text-sm font-bold text-gray-800">Project members</h3>
      {error && <p role="alert" className="text-xs text-red-700">{error}</p>}
      <table className="w-full text-sm">
        <tbody>
          {members.map(m => (
            <tr key={m.user_id} className="border-b border-gray-50">
              <td className="py-2 pr-3"><span className="font-medium">{m.username}</span>{m.display_name && <span className="ml-2 text-xs text-gray-400">{m.display_name}</span>}</td>
              <td className="py-2 pr-3">
                {canManage
                  ? <select aria-label={`Role of ${m.username}`} value={m.role} onChange={e => run(() => putMember(projectId, m.user_id, e.target.value))} className="text-xs border border-gray-200 rounded-lg px-2 py-1">
                      {ROLES.map(r => <option key={r} value={r}>{r}</option>)}
                    </select>
                  : <span className="text-xs text-gray-600">{m.role}</span>}
              </td>
              <td className="py-2 text-right">
                {canManage && <button onClick={() => run(() => deleteMember(projectId, m.user_id))} className="text-xs text-red-600 hover:underline">Remove</button>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {canManage && (
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <input type="search" aria-label="Find a user by username" placeholder="Find a user by username" value={query} onChange={e => setQuery(e.target.value)}
                   className="text-sm border border-gray-200 rounded-lg px-3 py-1.5 flex-1" />
            <select aria-label="Role for the new member" value={newRole} onChange={e => setNewRole(e.target.value)} className="text-xs border border-gray-200 rounded-lg px-2 py-1.5">
              {ROLES.map(r => <option key={r} value={r}>{r}</option>)}
            </select>
          </div>
          {query.trim().length > 0 && query.trim().length < MIN_QUERY && <p className="text-xs text-gray-500">Type at least {MIN_QUERY} characters to search for a user.</p>}
          <ul className="space-y-1">
            {offered.map(u => (
              <li key={u.id} className="flex items-center gap-2 text-sm">
                <span className="font-medium">{u.username}</span>{u.display_name && <span className="text-xs text-gray-400">{u.display_name}</span>}
                <button onClick={() => run(async () => { await putMember(projectId, u.id, newRole); setQuery(''); })} className="ml-auto text-xs px-2 py-1 rounded-lg bg-blue-600 text-white">Add as {newRole}</button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

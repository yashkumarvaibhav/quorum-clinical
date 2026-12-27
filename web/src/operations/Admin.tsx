import { useState } from 'react'
import { ArrowLeft, ArrowRight, Check, KeyRound, UserPlus } from 'lucide-react'
import {
  members,
  permissions,
  roleKeys,
  roles,
  type Member,
  type Role,
} from './sample'
import { api } from '../client'
import { useResource } from './resource'
import { Badge, Dialog, NoMatches, SearchBox } from './common'

function Permissions() {
  return (
    <>
      <div className="op-heading">
        <div>
          <h1>Role permissions</h1>
          <p>
            One role per member. No role can see patient details or refused
            counts.
          </p>
        </div>
        <a className="op-link" href="#members">
          <ArrowLeft size={16} />
          Back to members
        </a>
      </div>
      <div className="op-box">
        {roleKeys.map((key) => (
          <section className="op-permissions" key={key}>
            <h2>{roles[key][0]}</h2>
            <div>
              {permissions[key].map((action) => (
                <p key={action}>
                  <Check size={17} />
                  {action}
                </p>
              ))}
            </div>
          </section>
        ))}
      </div>
    </>
  )
}

function MemberForm({
  connected,
  busy,
  issue,
  member,
  close,
  save,
  roster,
}: {
  connected?: boolean
  busy: boolean
  issue: string
  member: Member | null
  close: () => void
  save: (member: Member, message: string) => void
  roster: Member[]
}) {
  const [role, choose] = useState<Role>(member?.role ?? 'researcher')
  const [error, setError] = useState('')
  const [confirm, request] = useState(false)
  const invited = member?.status === 'Invited'
  const blocked = member?.status === 'Blocked'
  const blockAction = blocked ? 'Restore access' : 'Block access'
  const feedback = busy ? (
    <p role="status">Saving access…</p>
  ) : issue ? (
    <p className="issue" role="alert">
      {issue}
    </p>
  ) : null
  if (member && confirm)
    return (
      <Dialog key="confirm" title={blockAction + '?'} close={close}>
        <p>
          {member.email}{' '}
          {blocked
            ? 'will regain access as ' + roles[member.role][0]
            : connected
              ? 'will be signed out and lose access to this hospital'
              : 'will have no access to this sample workspace'}
          . You can change this again in Members.
        </p>
        {feedback}
        <div className="op-buttons">
          <button className="op-link" onClick={() => request(false)}>
            Go back
          </button>
          <button
            className="button"
            disabled={busy}
            onClick={() => {
              const status = blocked ? 'Active' : 'Blocked'
              save(
                { ...member, status },
                member.email + (blocked ? ' restored.' : ' blocked.'),
              )
            }}
          >
            Confirm {blocked ? 'restore' : 'block'}
          </button>
        </div>
      </Dialog>
    )
  return (
    <Dialog title={member ? 'Manage access' : 'Invite a member'} close={close}>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (member) {
            save(
              { ...member, role },
              member.email + ' changed to ' + roles[role][0] + '.',
            )
            return
          }
          const email = String(new FormData(e.currentTarget).get('email'))
            .trim()
            .toLowerCase()
          if (
            !connected &&
            !/@(example\.(org|net|com)|[\w.-]+\.test)$/.test(email)
          ) {
            setError(
              'Use a fictional email at example.org, example.com, example.net or a .test domain.',
            )
            return
          }
          if (roster.some((item) => item.email === email)) {
            setError(
              'This address is already listed. Manage the existing member instead.',
            )
            return
          }
          save(
            { name: email.split('@')[0], email, role, status: 'Invited' },
            email + ' invited as ' + roles[role][0] + '. No email sent.',
          )
        }}
      >
        {member ? (
          <div>
            <strong>{member.name}</strong>
            <p>{member.email}</p>
          </div>
        ) : (
          <>
            <label>
              Email address
              <input
                type="email"
                name="email"
                required
                autoComplete="off"
                maxLength={100}
                placeholder="name@example.org"
                onChange={() => setError('')}
              />
            </label>
            <small>
              {connected
                ? 'Use a fictional address. You’ll receive a one-time code to share privately. No email is sent.'
                : 'Use a fictional address at example.org. This sample sends no email.'}
            </small>
            {error && (
              <p role="alert" className="issue">
                {error}
              </p>
            )}
          </>
        )}
        <label>
          Role
          <select value={role} onChange={(e) => choose(e.target.value as Role)}>
            {roleKeys.map((key) => (
              <option key={key} value={key}>
                {roles[key][0]}
              </option>
            ))}
          </select>
        </label>
        <div className="op-grants" aria-live="polite">
          {permissions[role].map((text) => (
            <p key={text}>
              <Check size={16} />
              {text}
            </p>
          ))}
          {blocked && <small>Access stays blocked until restored.</small>}
        </div>
        {connected && member && (
          <small>
            {invited
              ? 'A new code will replace the previous invitation.'
              : 'Changing the role ends all current sessions.'}
          </small>
        )}
        {feedback}
        <div className="op-buttons">
          {member && !invited && (
            <button
              className="op-danger"
              type="button"
              onClick={() => request(true)}
            >
              {blockAction}
            </button>
          )}
          <button type="button" className="op-link" onClick={close}>
            Cancel
          </button>
          <button
            className="button"
            disabled={
              busy || (role === member?.role && !(connected && invited))
            }
          >
            {connected && invited
              ? 'Reissue invitation'
              : member
                ? 'Save role'
                : 'Invite'}
          </button>
        </div>
      </form>
    </Dialog>
  )
}

export function Admin({
  page,
  paused,
  connected,
  demo,
}: {
  page: string
  paused: boolean
  connected?: boolean
  demo?: boolean
}) {
  const [sample, update] = useState(members)
  const directory = useResource<Omit<Member, 'name'>[]>(
    connected ? '/admin/members' : '',
    'members',
  )
  const roster = connected
    ? (directory.data ?? []).map((m) => ({ ...m, name: m.email.split('@')[0] }))
    : sample
  const [busy, wait] = useState(false)
  const [issue, fail] = useState('')
  const [ticket, show] = useState('')
  function close() {
    if (!busy) {
      edit(undefined)
      fail('')
    }
  }
  async function change(next: Member, note: string) {
    wait(true)
    fail('')
    const { email, role, status } = next
    try {
      if (status === 'Invited') {
        const result = await api<{ invitation: string }>('/admin/invite', {
          email,
          role,
        })
        show(result.invitation)
        inform('Invitation ready for ' + email + '.')
      } else {
        if (status !== selected?.status)
          await api('/admin/block', { email, blocked: status === 'Blocked' })
        else await api('/admin/role', { email, role })
        inform(note)
      }
      edit(undefined)
      clear()
      directory.reload()
    } catch (e) {
      fail(
        e instanceof Error && e.name === 'Error'
          ? e.message
          : 'Refresh the directory before trying again.',
      )
    } finally {
      wait(false)
    }
  }
  const [query, search] = useState('')
  const [status, filter] = useState('')
  const [selection, edit] = useState<Member | null | undefined>()
  const selected = selection
    ? roster.find((m) => m.email === selection.email)
    : selection
  const [message, inform] = useState('')
  const matches = roster.filter(
    (item) =>
      (!status || item.status === status) &&
      [item.email, item.name, roles[item.role][0]].some((text) =>
        text.toLowerCase().includes(query.trim().toLowerCase()),
      ),
  )
  function clear() {
    search('')
    filter('')
  }
  if (paused) return null
  if (ticket)
    return (
      <Dialog title="One-time invitation" close={() => show('')}>
        <p>
          {message} Share this code privately with the verified recipient. It
          expires in 24 hours. Closing this window hides the code.
        </p>
        <label>
          Invitation code
          <input readOnly value={ticket} onFocus={(e) => e.target.select()} />
        </label>
        <div className="op-buttons">
          <button className="button" onClick={() => show('')}>
            Done
          </button>
        </div>
      </Dialog>
    )
  if (page === 'permissions') return <Permissions />
  if (connected && !directory.data) return directory.notice
  return (
    <>
      <div className="op-heading">
        <div>
          <h1>Members</h1>
          <p>
            {!connected
              ? 'Sample access changes last until you leave or reload.'
              : demo
                ? 'Only demo accounts appear here. Sign in as an administrator outside the demo to manage accounts.'
                : 'Manage access to this hospital. Another administrator must change your own access.'}
          </p>
        </div>
        {!demo && (
          <button className="button" onClick={() => edit(null)}>
            <UserPlus size={18} />
            Invite member
          </button>
        )}
      </div>
      <div className="op-tools">
        <SearchBox
          label="Search name, email or role"
          value={query}
          change={search}
        />
        <select
          aria-label="Access status"
          value={status}
          onChange={(e) => filter(e.target.value)}
        >
          <option value="">All statuses</option>
          <option>Active</option>
          <option>Invited</option>
          <option>Blocked</option>
        </select>
        <a className="op-link" href="#permissions">
          <KeyRound size={16} />
          Role permissions
          <ArrowRight size={15} />
        </a>
      </div>
      {message && (
        <div className="op-message" role="status">
          {message}
          <button className="op-link" onClick={() => inform('')}>
            Dismiss
          </button>
        </div>
      )}
      <section className="op-box" aria-label="Team members">
        {!matches.length && <NoMatches clear={clear} />}
        {matches.map((member) => (
          <div className="op-member" key={member.email}>
            <div className="op-person">
              <span aria-hidden="true">
                {member.name
                  .split(' ')
                  .map((word) => word[0])
                  .join('')
                  .toUpperCase()}
              </span>
              <div>
                <strong>{member.name}</strong>
                {member.name !== member.email && <small>{member.email}</small>}
              </div>
            </div>
            <span>{roles[member.role][0]}</span>
            <Badge>{member.status}</Badge>
            {demo && !member.self ? (
              <small>Read only</small>
            ) : member.self ? (
              <small>You</small>
            ) : (
              <button
                aria-label={'Manage ' + member.email}
                className="op-link"
                onClick={() => {
                  if (connected) directory.reload()
                  edit(member)
                }}
              >
                Manage
              </button>
            )}
          </div>
        ))}
      </section>
      {selected !== undefined && (
        <MemberForm
          member={selected}
          roster={roster}
          connected={connected}
          busy={busy}
          issue={issue}
          close={close}
          save={(next, note) => {
            if (connected) {
              void change(next, note)
              return
            }
            if (!selected) clear()
            update(
              selected
                ? roster.map((item) => (item === selected ? next : item))
                : [next, ...roster],
            )
            inform(note)
            edit(undefined)
          }}
        />
      )}
    </>
  )
}

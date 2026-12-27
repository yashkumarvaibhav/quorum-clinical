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
  member,
  close,
  save,
  roster,
}: {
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
  if (member && confirm)
    return (
      <Dialog key="confirm" title={blockAction + '?'} close={close}>
        <p>
          {member.email}{' '}
          {blocked
            ? 'will regain access as ' + roles[member.role][0]
            : 'will have no access to this sample workspace'}
          . You can change this again in Members.
        </p>
        <div className="op-buttons">
          <button className="op-link" onClick={() => request(false)}>
            Go back
          </button>
          <button
            className="button"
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
          if (!/@(example\.(org|net|com)|[\w.-]+\.test)$/.test(email)) {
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
              Use a fictional address at example.org. This sample sends no
              email.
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
          <button className="button" disabled={role === member?.role}>
            {member ? 'Save role' : 'Invite'}
          </button>
        </div>
      </form>
    </Dialog>
  )
}

export function Admin({ page, paused }: { page: string; paused: boolean }) {
  const [roster, update] = useState(members)
  const [query, search] = useState('')
  const [status, filter] = useState('')
  const [selected, edit] = useState<Member | null | undefined>()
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
  if (page === 'permissions') return <Permissions />
  return (
    <>
      <div className="op-heading">
        <div>
          <h1>Members</h1>
          <p>Sample access changes last until you leave or reload.</p>
        </div>
        <button className="button" onClick={() => edit(null)}>
          <UserPlus size={18} />
          Invite member
        </button>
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
                <small>{member.email}</small>
              </div>
            </div>
            <span>{roles[member.role][0]}</span>
            <Badge>{member.status}</Badge>
            {member.self ? (
              <small>You</small>
            ) : (
              <button
                aria-label={'Manage ' + member.email}
                className="op-link"
                onClick={() => edit(member)}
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
          close={() => edit(undefined)}
          save={(next, note) => {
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

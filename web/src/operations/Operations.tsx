import { useEffect, useState, type ReactNode } from 'react'
import {
  Database,
  History,
  Files,
  FlaskConical,
  LoaderCircle,
  LogOut,
  RotateCcw,
  ScrollText,
  ShieldCheck,
  TestTubes,
  Users,
} from 'lucide-react'
import { invented, source } from '../source'
import { Brand } from '../shared'
import { roles, type Role } from './sample'
import { Manager } from './Manager'
import { Officer } from './Officer'
import { Activity, AiSettings } from '../Ai'
import { Changes } from './Changes'
import { Admin } from './Admin'
import './operations.css'

const pages = {
  changes: ['Change log', History, '', ''],
  connections: ['Connections', Database, '', ''],
  permissionsAI: ['AI permissions', ShieldCheck, '', ''],
  activity: ['AI activity', ScrollText, '', ''],
  loads: [
    'Load history',
    Files,
    'No loads yet',
    'File reports will appear after the first import.',
  ],
  units: [
    'Unit review',
    FlaskConical,
    'No units to review',
    'After an import, test results that need review will appear here.',
  ],
  inputs: [
    'Bad inputs',
    TestTubes,
    'No input checks yet',
    'Import the sample files to see which records failed.',
  ],
  decisions: [
    'Decision log',
    ScrollText,
    'No requests yet',
    'Answered and refused questions will appear here.',
  ],
  members: [
    'Members',
    Users,
    'No members yet',
    'Invite someone to join this sample workspace.',
  ],
  permissions: [
    'Permissions',
    ShieldCheck,
    'No roles configured',
    'Set up roles before giving anyone access.',
  ],
} as const
type Staff = Exclude<Role, 'researcher'>
export const home = {
  manager: 'loads',
  officer: 'decisions',
  admin: 'members',
} as const
const tabs = {
  manager: ['loads', 'units', 'inputs'],
  officer: ['decisions', 'permissionsAI', 'activity', 'changes'],
  admin: ['members', 'permissions', 'connections', 'changes'],
} as const

export function Operations({
  role,
  route,
  connected,
  demo,
  children,
}: {
  role: Staff
  route: string
  connected?: boolean
  demo?: boolean
  children?: ReactNode
}) {
  const visible = tabs[role].filter(
    (k) =>
      connected || !['connections', 'permissionsAI', 'activity', 'changes'].includes(k),
  )
  const page = visible.find((key) => key === route) ?? home[role]
  const [title, , empty, hint] = pages[page]
  const [done, finish] = useState(false)
  const simulation =
    !connected && new URLSearchParams(location.search).get('simulate')
  const phase =
    !done &&
    ['loading', 'empty', 'error'].find(
      (mode) => simulation === page + '-' + mode,
    )
  useEffect(() => {
    document.title =
      title +
      ' · ' +
      roles[role][0] +
      (connected ? ' · Quorum' : ' · Quorum demo')
    document
      .querySelector<HTMLElement>('.ops main')
      ?.focus({ preventScroll: true })
  }, [page, role, phase])
  const notice = phase && (
    <div className="op-empty" role={phase === 'error' ? 'alert' : 'status'}>
      {phase === 'loading' && <LoaderCircle className="spin" />}
      <h1>
        {phase === 'empty'
          ? empty
          : phase === 'loading'
            ? 'Loading ' + title.toLowerCase() + '…'
            : 'Couldn’t load ' + title.toLowerCase()}
      </h1>
      <p>
        {phase === 'empty'
          ? hint
          : phase === 'loading'
            ? 'Waiting for sample data.'
            : 'Your session is still open. Try loading the sample again.'}
      </p>
      <button className="button" onClick={() => finish(true)}>
        <RotateCcw size={16} />
        {phase === 'error'
          ? 'Try again'
          : phase === 'loading'
            ? 'Continue demo'
            : 'Load sample data'}
      </button>
    </div>
  )
  return (
    <div className="ops">
      <header>
        <div className="op-width">
          <Brand />
          <nav aria-label={roles[role][0]}>
            {visible.map((key) => {
              const [label, Icon] = pages[key]
              return (
                <a
                  href={'#' + key}
                  key={key}
                  aria-current={page === key ? 'page' : undefined}
                >
                  <Icon size={17} />
                  {label}
                </a>
              )
            })}
          </nav>
          <div className="identity">
            <span>{roles[role][0]}</span>
            <a
              href={connected ? '#signout' : '#signin'}
              aria-label="Sign out"
              title="Sign out to switch roles"
            >
              <LogOut size={18} />
            </a>
          </div>
        </div>
      </header>
      <main className="op-width" tabIndex={-1}>
        <div className="op-source">
          <Database size={15} />{' '}
          {page === 'changes'
            ? demo ? 'Demo · Server changes only' : 'Hospital settings and access'
            : invented
            ? role === 'officer' ? 'Invented patients · Decisions from all demo visits' : source
            : connected
            ? role === 'officer'
              ? demo ? 'Loaded files · Decisions from all demo visits' : 'Decisions for this hospital’s sample data'
              : role === 'manager'
                ? 'Import checks for this hospital’s sample data'
                : demo
                  ? 'Demo accounts · Read only'
                  : 'Hospital accounts for this sample workspace'
            : 'Practice only. Changes end when you leave.'}
        </div>
        {notice}
        {role === 'manager' && (
          <Manager
            page={page}
            paused={!!phase}
            connected={connected}
            demo={demo}
          />
        )}
        {(page === 'connections' || page === 'permissionsAI') && (
          <AiSettings admin={role === 'admin'} />
        )}
        {page === 'activity' && <Activity officer demo={demo} />}
        {page === 'changes' && <Changes />}
        {role === 'admin' && (page === 'members' || page === 'permissions') && (
          <Admin
            page={page}
            paused={!!phase}
            connected={connected}
            demo={demo}
          />
        )}
        {role === 'officer' &&
          page === 'decisions' &&
          !phase &&
          (children ?? <Officer />)}
      </main>
    </div>
  )
}

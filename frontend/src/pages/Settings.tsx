import { useState, type FormEvent } from 'react'
import { Accessibility, Cable, SlidersHorizontal, UserRound } from 'lucide-react'
import { Card } from '../components/common/Card'
import { Button } from '../components/common/Button'
import { AuthField, LocalOnly } from '../components/auth/AuthFrame'
import { readProfile, saveProfile, validateProfile } from '../components/auth/localProfile'
import { HealthPanel, ModePicker } from '../components/settings/SettingsControls'
import { readPreferences, savePreferences } from '../components/settings/preferences'

const sections = [
  { id: 'profile', label: 'Profile', icon: UserRound },
  { id: 'defaults', label: 'Default mode', icon: SlidersHorizontal },
  { id: 'connection', label: 'Backend connection', icon: Cable },
  { id: 'accessibility', label: 'Accessibility', icon: Accessibility },
] as const
type Section = typeof sections[number]['id']

export default function Settings() {
  const [section, setSection] = useState<Section>('profile')
  const [profile, setProfile] = useState(readProfile)
  const [name, setName] = useState(() => readProfile()?.name ?? '')
  const [email, setEmail] = useState(() => readProfile()?.email ?? '')
  const [prefs, setPrefs] = useState(readPreferences)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  function changeSection(id: Section) { setSection(id); setMessage(''); setError('') }
  function submitProfile(event: FormEvent) {
    event.preventDefault()
    setMessage('')
    const invalid = validateProfile(name, email)
    if (invalid) { setError(invalid); return }
    if (!saveProfile(name, email)) { setError('Could not save the local profile. Check browser storage settings.'); return }
    setProfile(readProfile()); setError(''); setMessage('Profile saved on this browser.')
  }
  function savePrefs() {
    setMessage('')
    if (!savePreferences(prefs)) { setError('Could not save preferences. Check browser storage settings.'); return }
    setError(''); setMessage('Preferences saved on this browser.')
  }
  function cancel() {
    const saved = readProfile()
    setProfile(saved); setName(saved?.name ?? ''); setEmail(saved?.email ?? '')
    setPrefs(readPreferences()); setError(''); setMessage('')
  }
  return (
    <div className="mx-auto flex w-full max-w-[1160px] flex-col gap-6">
      <header><h1 className="h1">Settings</h1><p className="mt-2 text-ink-muted">Manage your local profile and workspace preferences.</p></header>
      <div className="grid min-w-0 gap-5 lg:grid-cols-[230px_minmax(0,1fr)]">
        <nav aria-label="Settings sections" className="flex flex-wrap gap-2 lg:flex-col">
          {sections.map(({ id, label, icon: Icon }) => <button type="button" key={id} aria-current={section === id ? 'page' : undefined}
            onClick={() => changeSection(id)} className={`flex items-center gap-3 rounded-xl px-4 py-3 text-left text-sm font-bold ${section === id ? 'bg-indigo-tint text-indigo-text' : 'text-ink-muted hover:bg-mist'}`}>
            <Icon size={19} aria-hidden />{label}
          </button>)}
        </nav>
        <Card className="min-w-0 p-5 sm:p-8">
          {section === 'profile' && <form noValidate onSubmit={submitProfile} className="flex flex-col gap-5">
            <div><h2 className="text-xl font-extrabold">Profile</h2><p className="help mt-1">Edit the name and email saved on this browser.</p></div>
            {!profile && <p className="rounded-xl bg-mist p-4 text-sm">No local profile yet. Enter your details to create one.</p>}
            <AuthField label="Name" value={name} autoComplete="name" onChange={(e) => setName(e.target.value)} />
            <AuthField label="Email" type="email" value={email} autoComplete="email" onChange={(e) => setEmail(e.target.value)} />
            <LocalOnly />
            <div className="flex gap-3"><Button type="submit">Save profile</Button><Button type="button" variant="secondary" onClick={cancel}>Cancel</Button></div>
          </form>}
          {section === 'defaults' && <div className="flex flex-col gap-5">
            <div><h2 className="text-xl font-extrabold">Default mode</h2><p className="help mt-1">Choose the preferred build mode for this browser.</p></div>
            <ModePicker mode={prefs.mode} onChange={(mode) => { setPrefs({ ...prefs, mode }); setMessage('') }} />
            <div className="flex gap-3"><Button onClick={savePrefs}>Save preferences</Button><Button variant="secondary" onClick={cancel}>Cancel</Button></div>
          </div>}
          {section === 'connection' && <div className="flex flex-col gap-5"><div><h2 className="text-xl font-extrabold">Backend connection</h2><p className="help mt-1">Inspect the current backend health response.</p></div><HealthPanel /></div>}
          {section === 'accessibility' && <div className="flex flex-col gap-5">
            <div><h2 className="text-xl font-extrabold">Accessibility</h2><p className="help mt-1">Adjust motion in the application.</p></div>
            <button type="button" role="switch" aria-checked={prefs.reduceMotion} onClick={() => { setPrefs({ ...prefs, reduceMotion: !prefs.reduceMotion }); setMessage('') }}
              className="flex items-center justify-between gap-4 rounded-2xl border border-line p-4 text-left">
              <span><b>Reduce motion</b><span className="help mt-1 block">Minimize animations and transitions.</span></span>
              <span aria-hidden className={`relative h-7 w-12 shrink-0 rounded-full ${prefs.reduceMotion ? 'bg-indigo' : 'bg-line'}`}><span className={`absolute top-1 h-5 w-5 rounded-full bg-white ${prefs.reduceMotion ? 'left-6' : 'left-1'}`} /></span>
            </button>
            <div className="flex gap-3"><Button onClick={savePrefs}>Save preferences</Button><Button variant="secondary" onClick={cancel}>Cancel</Button></div>
          </div>}
          {error && <p role="alert" className="mt-4 text-sm font-semibold text-pink-text">{error}</p>}
          {message && <p role="status" className="mt-4 text-sm font-semibold text-mint-text">{message}</p>}
        </Card>
      </div>
    </div>
  )
}

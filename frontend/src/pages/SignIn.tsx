import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Button } from '../components/common/Button'
import { AuthField, AuthFrame, LocalOnly } from '../components/auth/AuthFrame'
import { readProfile, saveProfile, validEmail } from '../components/auth/localProfile'

export default function SignIn() {
  const navigate = useNavigate()
  const [email, setEmail] = useState(() => readProfile()?.email ?? '')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const [forgot, setForgot] = useState(false)
  const [notice, setNotice] = useState('')
  const [errors, setErrors] = useState<{ email?: string; password?: string; form?: string }>({})

  function submit(event: FormEvent) {
    event.preventDefault()
    const enteredPassword = password
    setPassword('')
    setShow(false)
    setNotice('')
    const next = {
      email: validEmail(email) ? undefined : 'Enter a valid email address.',
      password: forgot || enteredPassword ? undefined : 'Enter a password.',
    }
    setErrors(next)
    if (next.email || next.password) return
    if (forgot) {
      setNotice('This local profile has no password to reset. No email was sent. You can sign in with any nonempty password.')
      return
    }
    const previous = readProfile()
    const name = previous?.email.toLowerCase() === email.trim().toLowerCase() ? previous.name : email.trim().split('@')[0]
    if (!saveProfile(name, email)) {
      setErrors({ form: 'Could not save the local profile. Check your browser storage settings.' })
      return
    }
    navigate('/')
  }

  function switchForm() {
    setForgot(!forgot); setPassword(''); setShow(false); setErrors({}); setNotice('')
  }

  return (
    <AuthFrame>
      <div><h1 className="h1">{forgot ? 'Reset your password' : 'Welcome back'}</h1>
        <p className="mt-2 text-ink-muted">{forgot ? 'Local profiles do not have a stored password.' : 'Sign in to continue to your workspace.'}</p></div>
      <form noValidate autoComplete="off" onSubmit={submit} className="flex flex-col gap-4">
        <AuthField label="Email" type="email" autoComplete="email" placeholder="you@university.edu"
          value={email} onChange={(e) => setEmail(e.target.value)} error={errors.email} />
        {!forgot && <>
          <AuthField label="Password" type={show ? 'text' : 'password'} autoComplete="off" value={password}
            onChange={(e) => setPassword(e.target.value)} error={errors.password}
            trailing={<button type="button" className="rounded-lg bg-mist px-3 py-2 text-sm font-bold text-indigo-text" aria-pressed={show} onClick={() => setShow(!show)}>{show ? 'Hide' : 'Show'}</button>} />
          <button type="button" className="self-end text-sm font-bold text-indigo-text hover:underline" onClick={switchForm}>Forgot password?</button>
        </>}
        {errors.form && <p role="alert" className="text-sm text-pink-text">{errors.form}</p>}
        {notice && <p role="status" className="rounded-xl bg-mist p-3 text-sm">{notice}</p>}
        <Button type="submit" className="h-14 w-full text-base">{forgot ? 'Check reset options' : 'Sign in'}</Button>
      </form>
      {forgot ? <button type="button" className="font-bold text-indigo-text" onClick={switchForm}>Back to sign in</button> : <>
        <div className="flex items-center gap-3 text-sm text-ink-muted"><span className="h-px flex-1 bg-line" />or<span className="h-px flex-1 bg-line" /></div>
        <Link to="/" className="btn-secondary h-14">Try the demo workspace</Link>
        <p className="text-center text-sm text-ink-muted">New to AgentForge? <Link className="font-bold text-indigo-text" to="/sign-up">Create an account</Link></p>
      </>}
      <LocalOnly />
    </AuthFrame>
  )
}

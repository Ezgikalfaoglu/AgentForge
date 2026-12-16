import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Button } from '../components/common/Button'
import { AuthField, AuthFrame, LocalOnly } from '../components/auth/AuthFrame'
import { passwordRules, saveProfile, validEmail } from '../components/auth/localProfile'

const ruleLabels = ['At least 8 characters', 'Uppercase letter', 'Number', 'Symbol']

export default function SignUp() {
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<{ name?: string; email?: string; password?: string; form?: string }>({})
  const rules = passwordRules(password)
  const strength = rules.filter(Boolean).length

  function submit(event: FormEvent) {
    event.preventDefault()
    const validPassword = password.length >= 8
    setPassword('')
    const next = {
      name: name.trim() ? undefined : 'Enter your name.',
      email: validEmail(email) ? undefined : 'Enter a valid email address.',
      password: validPassword ? undefined : 'Use at least 8 characters.',
    }
    setErrors(next)
    if (next.name || next.email || next.password) return
    if (!saveProfile(name, email)) {
      setErrors({ form: 'Could not save the local profile. Check your browser storage settings.' })
      return
    }
    navigate('/welcome')
  }

  return (
    <AuthFrame signup>
      <div className="flex justify-between text-xs font-bold text-ink-muted">
        {['Profile', 'Workspace', 'Ready'].map((step, i) => <span key={step} className={i === 0 ? 'text-indigo-text' : ''}>{step}</span>)}
      </div>
      <div className="grid grid-cols-3 gap-2" aria-hidden>{[0, 1, 2].map((i) => <span key={i} className={`h-1.5 rounded-full ${i === 0 ? 'bg-indigo' : 'bg-line'}`} />)}</div>
      <div><h1 className="h1">Create your account</h1><p className="mt-2 text-ink-muted">Set up a profile on this browser.</p></div>
      <form noValidate autoComplete="off" onSubmit={submit} className="flex flex-col gap-4">
        <AuthField label="Full name" autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} error={errors.name} />
        <AuthField label="Email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} error={errors.email} />
        <AuthField label="Password" type="password" autoComplete="off" value={password}
          onChange={(e) => setPassword(e.target.value)} error={errors.password} />
        <div className="flex flex-col gap-2" aria-live="polite">
          <div className="flex items-center gap-3"><div className="flex flex-1 gap-1" role="meter" aria-label="Password strength" aria-valuemin={0} aria-valuemax={4} aria-valuenow={strength}>
            {[0, 1, 2, 3].map((i) => <span key={i} className={`h-2 flex-1 rounded-full ${i < strength ? strength === 4 ? 'bg-mint' : 'bg-peach' : 'bg-line'}`} />)}
          </div><span className="text-xs font-bold">{['Empty', 'Weak', 'Fair', 'Good', 'Strong'][strength]}</span></div>
          <ul className="grid gap-1 text-xs sm:grid-cols-2">{ruleLabels.map((label, i) => <li key={label} className={rules[i] ? 'text-mint-text' : 'text-ink-muted'}>{rules[i] ? '✓' : '○'} {label}</li>)}</ul>
        </div>
        {errors.form && <p role="alert" className="text-sm text-pink-text">{errors.form}</p>}
        <Button type="submit" className="h-14 w-full text-base">Create account</Button>
      </form>
      <p className="text-center text-sm text-ink-muted">Already have an account? <Link to="/sign-in" className="font-bold text-indigo-text">Sign in</Link></p>
      <LocalOnly />
    </AuthFrame>
  )
}

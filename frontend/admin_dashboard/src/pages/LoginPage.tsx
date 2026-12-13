import { ArrowRight, Eye, EyeOff, ShieldCheck, TrafficCone } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useAuth } from "../auth";

export function LoginPage() {
  const { login, loading, error, clearError } = useAuth();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [validation, setValidation] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    clearError();
    if (!identifier.trim() || !password) {
      setValidation("Enter your admin email and password to continue.");
      return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(identifier.trim())) {
      setValidation("Enter a valid admin email address.");
      return;
    }
    setValidation(null);
    await login(identifier.trim(), password);
  }

  return (
    <main className="login-screen">
      <section className="login-art">
        <div className="login-art-grid" />
        <div className="login-brand"><span className="login-brand-icon"><TrafficCone size={21} /></span><span>TRAFFIC<strong>AI</strong></span></div>
        <div className="login-copy">
          <div className="login-kicker"><span /> INTELLIGENT TRAFFIC GOVERNANCE</div>
          <h1>Safer roads<br />start with <em>better<br />decisions.</em></h1>
          <p>A unified command center for reviewing reports, supporting RTO decisions, and building safer communities.</p>
        </div>
        <div className="login-art-bottom">
          <div className="road-art"><span /><span /><span /></div>
          <div><strong>RTO COMMAND CENTER</strong><small>AI-powered decision support</small></div>
          <div className="login-art-status"><span /> SYSTEM READY</div>
        </div>
        <div className="decor-orb orb-one" /><div className="decor-orb orb-two" />
      </section>
      <section className="login-panel">
        <div className="login-form-wrap">
          <div className="form-shield"><ShieldCheck size={22} /></div>
          <div className="form-eyebrow">WELCOME BACK</div>
          <h2>RTO Admin Portal</h2>
          <p className="login-lead">Sign in with your authorized administrator account.</p>
          <form onSubmit={submit} noValidate>
            <label htmlFor="admin-email">Email address</label>
            <div className="field-wrap">
              <input
                autoComplete="username"
                id="admin-email"
                type="email"
                placeholder="name@rto.gov.in"
                value={identifier}
                onChange={(event) => setIdentifier(event.target.value)}
                disabled={loading}
              />
            </div>
            <label htmlFor="admin-password">Password</label>
            <div className="field-wrap password-field">
              <input
                autoComplete="current-password"
                id="admin-password"
                type={showPassword ? "text" : "password"}
                placeholder="Enter your password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                disabled={loading}
              />
              <button type="button" className="password-toggle" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword((visible) => !visible)}>
                {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
              </button>
            </div>
            {(validation || error) && <div className="form-error" role="alert">{validation || error}</div>}
            <button className="button login-button" type="submit" disabled={loading}>
              {loading ? <><span className="button-spinner" /> Verifying access…</> : <>Sign in securely <ArrowRight size={17} /></>}
            </button>
          </form>
          <div className="login-secure"><ShieldCheck size={15} /><span>Protected by secure administrator verification</span></div>
        </div>
        <div className="login-footer"><span>© {new Date().getFullYear()} TrafficAI RTO</span><span>Authorized personnel only</span></div>
      </section>
    </main>
  );
}

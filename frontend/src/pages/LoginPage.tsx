import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Eye, EyeOff, KeyRound, ShieldCheck } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';
import { Modal } from '../components/Modal';
import { useToast } from '../components/Toast';

export function LoginPage() {
  const { login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  // Forgot password modal state
  const [forgotOpen, setForgotOpen] = useState(false);
  const [forgotEmail, setForgotEmail] = useState('');
  const [resetTokenPreview, setResetTokenPreview] = useState<string | null>(null);
  const [resetTokenInput, setResetTokenInput] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmNewPassword, setConfirmNewPassword] = useState('');
  const [forgotStep, setForgotStep] = useState<'request' | 'reset'>('request');
  const [forgotMsg, setForgotMsg] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(email.trim(), password, rememberMe);
      showToast('Signed in successfully.', 'success');
      navigate('/dashboard');
    } catch (err: any) {
      setError(err?.message || 'Unable to sign in. Please verify your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (demoEmail: string, demoPw: string) => {
    setEmail(demoEmail);
    setPassword(demoPw);
    setError('');
  };

  const handleForgotRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setForgotMsg('');
    try {
      const res = await api.post('/api/auth/forgot-password', { email: forgotEmail });
      setForgotMsg(res.message);
      if (res.reset_token_preview) {
        setResetTokenPreview(res.reset_token_preview);
        setResetTokenInput(res.reset_token_preview);
      }
      setForgotStep('reset');
    } catch (err: any) {
      setForgotMsg(err?.message || 'Could not request reset token.');
    }
  };

  const handleResetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.post('/api/auth/reset-password', {
        token: resetTokenInput.trim(),
        new_password: newPassword,
        confirm_password: confirmNewPassword,
      });
      showToast(res.message, 'success');
      setForgotOpen(false);
      setForgotStep('request');
      setNewPassword('');
      setConfirmNewPassword('');
    } catch (err: any) {
      setForgotMsg(err?.message || 'Password reset failed.');
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-slate-50">
      {/* Left branding panel */}
      <div className="hidden lg:flex flex-col justify-between bg-[#0b1120] text-white p-12 relative overflow-hidden">
        <div className="absolute inset-0 opacity-15 bg-[radial-gradient(#6366f1_1px,transparent_1px)] [background-size:24px_24px]" />
        <div className="relative flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-indigo-700 flex items-center justify-center">
            <ShieldCheck className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="font-bold text-lg tracking-tight">ClassRescue</div>
            <div className="text-xs text-indigo-300">Smart Timetable AI</div>
          </div>
        </div>

        <div className="relative max-w-md">
          <h2 className="text-3xl font-bold leading-tight tracking-tight">
            Rescue disrupted schedules with zero clashes.
          </h2>
          <p className="mt-4 text-slate-300 text-sm leading-relaxed">
            Built for college timetable coordinators. Parse natural-language disruptions, inspect deterministic
            validation reports, approve changes atomically, and keep every student informed.
          </p>
          <div className="mt-8 rounded-2xl bg-slate-900/80 border border-slate-800 p-5 space-y-2.5 text-xs">
            <div className="text-indigo-300 font-semibold uppercase tracking-wider">Preloaded Demo Accounts</div>
            <div className="flex items-center justify-between gap-2 pt-1">
              <div>
                <div className="text-white font-semibold">Coordinator</div>
                <div className="text-slate-400">coordinator@rscoe.edu.in</div>
              </div>
              <button
                type="button"
                onClick={() => fillDemo('coordinator@rscoe.edu.in', 'ClassRescue@2026')}
                className="px-3 py-1.5 rounded-lg bg-indigo-600/30 hover:bg-indigo-600/50 text-indigo-200 font-semibold border border-indigo-500/30 transition-colors"
              >
                Use Demo
              </button>
            </div>
            <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-800">
              <div>
                <div className="text-white font-semibold">Admin</div>
                <div className="text-slate-400">admin@rscoe.edu.in</div>
              </div>
              <button
                type="button"
                onClick={() => fillDemo('admin@rscoe.edu.in', 'AdminRescue@2026')}
                className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold border border-slate-700 transition-colors"
              >
                Use Demo
              </button>
            </div>
          </div>
        </div>

        <div className="relative text-xs text-slate-500">
          AIgnite 2026 · JSPM’s RSCOE, Pune · Secure JWT + bcrypt authentication
        </div>
      </div>

      {/* Right login form */}
      <div className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md bg-white rounded-2xl border border-slate-200 shadow-sm p-8">
          <div className="lg:hidden flex items-center gap-2.5 mb-6">
            <div className="w-9 h-9 rounded-xl bg-indigo-600 flex items-center justify-center">
              <ShieldCheck className="w-5 h-5 text-white" />
            </div>
            <span className="font-bold text-lg text-slate-900">ClassRescue</span>
          </div>

          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Welcome back</h1>
          <p className="text-sm text-slate-500 mt-1">Sign in to manage your college timetable.</p>

          {error && (
            <div className="mt-4 rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-700 font-medium">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">College Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="coordinator@rscoe.edu.in"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">Password</label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 pr-10 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((s) => !s)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                  aria-label="Toggle password visibility"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <div className="flex items-center justify-between text-xs">
              <label className="inline-flex items-center gap-2 text-slate-600 cursor-pointer">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                />
                Remember session
              </label>
              <button
                type="button"
                onClick={() => {
                  setForgotEmail(email);
                  setForgotMsg('');
                  setForgotStep('request');
                  setResetTokenPreview(null);
                  setForgotOpen(true);
                }}
                className="font-semibold text-indigo-600 hover:text-indigo-700"
              >
                Forgot password?
              </button>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white font-semibold py-2.5 text-sm shadow-sm transition-colors"
            >
              {submitting ? 'Signing in...' : 'Sign in'}
              {!submitting && <ArrowRight className="w-4 h-4" />}
            </button>
          </form>

          {/* Mobile quick demo button */}
          <div className="lg:hidden mt-4 pt-4 border-t border-slate-100 flex items-center justify-between text-xs">
            <span className="text-slate-500">Demo coordinator account</span>
            <button
              type="button"
              onClick={() => fillDemo('coordinator@rscoe.edu.in', 'ClassRescue@2026')}
              className="font-semibold text-indigo-600"
            >
              Autofill Demo
            </button>
          </div>

          <p className="mt-6 text-center text-sm text-slate-500">
            New to ClassRescue?{' '}
            <Link to="/register" className="font-semibold text-indigo-600 hover:text-indigo-700">
              Create an account
            </Link>
          </p>
        </div>
      </div>

      {/* Forgot password modal */}
      <Modal
        open={forgotOpen}
        onClose={() => setForgotOpen(false)}
        title="Reset your password"
        subtitle="Generate a secure one-time password reset token"
        size="sm"
      >
        {forgotMsg && (
          <div className="mb-4 rounded-xl bg-indigo-50 border border-indigo-200 p-3 text-xs text-indigo-900">
            {forgotMsg}
            {resetTokenPreview && (
              <div className="mt-2 font-mono text-[11px] bg-white border border-indigo-200 rounded p-2 break-all">
                Token: {resetTokenPreview}
              </div>
            )}
          </div>
        )}

        {forgotStep === 'request' ? (
          <form onSubmit={handleForgotRequest} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">Registered Email</label>
              <input
                type="email"
                required
                value={forgotEmail}
                onChange={(e) => setForgotEmail(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                placeholder="coordinator@rscoe.edu.in"
              />
            </div>
            <button
              type="submit"
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold py-2.5"
            >
              <KeyRound className="w-4 h-4" /> Send Reset Token
            </button>
          </form>
        ) : (
          <form onSubmit={handleResetPassword} className="space-y-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Reset Token</label>
              <input
                required
                value={resetTokenInput}
                onChange={(e) => setResetTokenInput(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-mono focus:ring-2 focus:ring-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">New Password</label>
              <input
                type="password"
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Confirm New Password</label>
              <input
                type="password"
                required
                minLength={8}
                value={confirmNewPassword}
                onChange={(e) => setConfirmNewPassword(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              className="w-full rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold py-2.5"
            >
              Reset Password
            </button>
          </form>
        )}
      </Modal>
    </div>
  );
}


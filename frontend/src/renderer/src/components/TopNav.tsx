import { NavLink, useNavigate } from 'react-router-dom'

export default function TopNav() {
  const navigate = useNavigate()

  return (
    <nav className="topnav no-drag">
      <div className="topnav-logo">
        <span className="ast">✳</span>InterviewIQ
      </div>

      <div className="topnav-links">
        {([['/', 'Home'], ['/history', 'History'], ['/progress', 'Progress']] as [string, string][]).map(([to, label]) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) => `topnav-link ${isActive ? 'active' : ''}`}
          >
            {label}
          </NavLink>
        ))}
      </div>

      <div className="topnav-spacer" />

      <button
        className="btn btn-accent btn-sm no-drag"
        onClick={() => navigate('/new')}
        style={{ fontSize: 12.5, padding: '6px 14px', marginRight: 12 }}
      >
        + New interview
      </button>

      <span className="kbd">⌘ K</span>
      <div
        className="avatar no-drag"
        onClick={() => navigate('/profile')}
        title="Profile & resume"
        style={{ cursor: 'pointer' }}
      >YK</div>
    </nav>
  )
}

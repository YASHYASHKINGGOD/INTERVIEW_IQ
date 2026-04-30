import { NavLink, useNavigate } from 'react-router-dom'

function HomeIcon() {
  return (
    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M2 6.5L8 2l6 4.5V14H2V6.5z" strokeLinejoin="round" />
      <path d="M6 14v-4h4v4" strokeLinejoin="round" />
    </svg>
  )
}

function HistoryIcon() {
  return (
    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <circle cx="8" cy="8" r="6" />
      <path d="M8 5v3.5l2 1.5" strokeLinecap="round" />
    </svg>
  )
}

function RecordIcon() {
  return (
    <svg viewBox="0 0 16 16" fill="currentColor">
      <circle cx="8" cy="8" r="5" />
    </svg>
  )
}

export default function Sidebar() {
  const navigate = useNavigate()

  return (
    <div className="sidebar">
      <div className="titlebar" />
      <div className="sidebar-logo">
        <span className="dot" />
        InterviewIQ
      </div>

      <NavLink to="/" end className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
        <HomeIcon />
        Home
      </NavLink>

      <NavLink to="/history" className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
        <HistoryIcon />
        History
      </NavLink>

      <div style={{ flex: 1 }} />

      <button
        className="btn btn-primary no-drag"
        style={{ width: '100%', marginBottom: 8 }}
        onClick={() => navigate('/new')}
      >
        <RecordIcon />
        New Interview
      </button>
    </div>
  )
}

"use client";

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { 
  Briefcase, 
  UsersThree, 
  Calendar, 
  Clock, 
  Target, 
  SquaresFour, 
  Users, 
  CalendarCheck, 
  ChartLineUp, 
  Gear, 
  ArrowRight, 
  RocketLaunch, 
  PaperPlaneTilt, 
  MagnifyingGlass, 
  EnvelopeSimple, 
  PaperPlane, 
  CalendarPlus, 
  Heartbeat 
} from '@phosphor-icons/react';

import '../styles/dashboard.css';

export default function Dashboard() {
  const router = useRouter();
  const [isRedirecting, setIsRedirecting] = useState(false);
  const [loaderMessage, setLoaderMessage] = useState('');
  
  // Counters State
  const [activePipelines, setActivePipelines] = useState(0);
  const [candidates, setCandidates] = useState(0);
  const [interviews, setInterviews] = useState(0);
  
  // Wait for component mount to animate
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
    
    // Animate counters
    const animateStat = (target: number, setter: (val: number) => void) => {
      let current = 0;
      const speed = 200;
      const inc = target / speed;
      
      const updateCount = () => {
        if (current < target) {
          current += inc;
          setter(Math.ceil(current));
          setTimeout(updateCount, 15);
        } else {
          setter(target);
        }
      };
      setTimeout(updateCount, 500);
    };

    animateStat(12, setActivePipelines);
    animateStat(148, setCandidates);
    animateStat(24, setInterviews);
  }, []);

  const initiateRedirect = (loadingMessage: string) => {
    setLoaderMessage(loadingMessage || 'Connecting to Gen-AI backend...');
    setIsRedirecting(true);
    
    // Simulate processing time then redirect to the original Next.js pipeline page
    setTimeout(() => {
      router.push('/pipeline');
    }, 1500);
  };

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    initiateRedirect('Initializing pipeline & redirecting to main application...');
  };

  if (!mounted) return null; // Prevent hydration errors

  return (
    <>
      <div className="app-container">
        {/* Sidebar */}
        <aside className="sidebar">
          <div className="logo-area">
            <Target weight="fill" className="text-blue-500" size={28} />
            <span>TalentScout</span>
          </div>
          <nav className="nav-links">
            <Link href="/" className="active"><SquaresFour size={20} /> Dashboard</Link>
            <Link href="/pipeline"><Users size={20} /> Candidates</Link>
            <Link href="/pipeline"><CalendarCheck size={20} /> Interviews</Link>
            <Link href="/pipeline"><ChartLineUp size={20} /> Analytics</Link>
            <Link href="/pipeline"><Gear size={20} /> Settings</Link>
          </nav>
          <div className="redirect-box">
            <p>Ready to jump into the main app?</p>
            <button 
              onClick={() => initiateRedirect('Opening main application...')} 
              className="btn-primary"
            >
              Open Gen-AI App <ArrowRight size={16} />
            </button>
          </div>
        </aside>

        {/* Main Content */}
        <main className="main-content dashboard-theme">
          <header className="top-header">
            <div className="header-titles">
              <h1>Intelligent Talent Acquisition Assistant</h1>
              <p>AI-Powered Recruitment Pipeline</p>
            </div>
            <div className="header-actions">
              <label className="toggle-switch">
                <span className="toggle-label">Sample Data</span>
                <input type="checkbox" defaultChecked />
                <span className="slider round"></span>
              </label>
              <div className="user-profile">
                <img src="https://ui-avatars.com/api/?name=Recruiter&background=0D8ABC&color=fff" alt="User" />
              </div>
            </div>
          </header>

          {/* Stats Row */}
          <section className="stats-grid">
            <div className="stat-card">
              <div className="stat-icon blue"><Briefcase weight="fill" /></div>
              <div className="stat-info">
                <h3>Active Pipelines</h3>
                <div className="stat-value">{activePipelines}</div>
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-icon green"><UsersThree weight="fill" /></div>
              <div className="stat-info">
                <h3>Candidates in Pipeline</h3>
                <div className="stat-value">{candidates}</div>
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-icon purple"><Calendar weight="fill" /></div>
              <div className="stat-info">
                <h3>Interviews Scheduled</h3>
                <div className="stat-value">{interviews}</div>
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-icon orange"><Clock weight="fill" /></div>
              <div className="stat-info">
                <h3>Avg Time to Hire</h3>
                <div className="stat-value">18 <span className="unit">days</span></div>
              </div>
            </div>
          </section>

          {/* Pipeline Manager Section */}
          <section className="module card-blue">
            <div className="module-header">
              <RocketLaunch weight="fill" size={24} className="text-blue-500" />
              <h2>Recruitment Pipeline Manager</h2>
            </div>
            <p className="module-desc">Submit job descriptions to instantiate the full recruitment pipeline.</p>
            <form onSubmit={handleFormSubmit}>
              <div className="form-group">
                <label htmlFor="job-description">Job Description / Recruitment Request</label>
                <textarea 
                  id="job-description" 
                  rows={3} 
                  placeholder="Describe the position, requirements, and any specific instructions for the acquisition pipeline..."
                ></textarea>
              </div>
              <div className="action-footer">
                <button type="submit" className="btn-solid blue hover-lift">
                  <PaperPlaneTilt size={18} /> Initialize Pipeline
                </button>
              </div>
            </form>
          </section>

          {/* Interactive Modules Grid */}
          <div className="modules-grid dashboard-grid">
            {/* Sourcing */}
            <section className="module card-green">
              <div className="module-header">
                <MagnifyingGlass weight="fill" size={24} className="text-emerald-500" />
                <h2>Candidate Sourcing</h2>
              </div>
              <p className="module-desc">Find and rank candidates matching your job requirements.</p>
              <div className="module-content">
                <div className="search-params">
                  <div className="tag">5+ years Python</div>
                  <div className="tag">Machine Learning</div>
                  <div className="tag">Cloud (AWS/GCP)</div>
                </div>
                <div className="results-preview">
                  <div className="result-item">
                    <img src="https://ui-avatars.com/api/?name=Jane+Doe&background=random" alt="Jane" />
                    <div>
                      <h4>Jane Doe</h4>
                      <span>Senior ML Engineer (98% Match)</span>
                    </div>
                  </div>
                  <div className="result-item">
                    <img src="https://ui-avatars.com/api/?name=Alex+Smith&background=random" alt="Alex" />
                    <div>
                      <h4>Alex Smith</h4>
                      <span>Data Scientist (92% Match)</span>
                    </div>
                  </div>
                </div>
              </div>
              <div className="action-footer">
                <button 
                  onClick={() => initiateRedirect('Executing "Source Candidates" in main application...')}
                  className="btn-solid green hover-lift"
                >
                  <Users size={18} /> Source Candidates
                </button>
              </div>
            </section>

            {/* Engagement */}
            <section className="module card-teal">
              <div className="module-header">
                <EnvelopeSimple weight="fill" size={24} className="text-teal-500" />
                <h2>Candidate Engagement</h2>
              </div>
              <p className="module-desc">Generate personalized outreach emails and strategies.</p>
              <div className="module-content">
                <div className="engagement-strategy">
                  <h4>Current Strategy</h4>
                  <p>Multi-touch approach: Initial personalized email, followed by LinkedIn connection request. Wait a week and follow-up sharing relevant industry content.</p>
                </div>
              </div>
              <div className="action-footer">
                <button 
                  onClick={() => initiateRedirect('Executing "Generate Outreach" in main application...')}
                  className="btn-solid teal hover-lift"
                >
                  <PaperPlane size={18} /> Generate Outreach
                </button>
              </div>
            </section>

            {/* Interview Scheduling */}
            <section className="module card-purple">
              <div className="module-header">
                <CalendarPlus weight="fill" size={24} className="text-purple-500" />
                <h2>Interview Scheduling</h2>
              </div>
              <p className="module-desc">Coordinate and schedule candidate interviews efficiently.</p>
              <div className="module-content">
                <div className="form-group empty">
                  <input type="text" placeholder="Candidate details, preference dates/times, interviewer availability..." className="glass-input" />
                </div>
              </div>
              <div className="action-footer">
                <button 
                  onClick={() => initiateRedirect('Executing "Schedule Interviews" in main application...')}
                  className="btn-solid purple hover-lift"
                >
                  <CalendarCheck size={18} /> Schedule Interviews
                </button>
              </div>
            </section>

            {/* Pipeline Health */}
            <section className="module card-light">
              <div className="module-header text-dark">
                <Heartbeat weight="fill" size={24} className="text-slate-800" />
                <h2 className="text-dark">Pipeline Health</h2>
              </div>
              <p className="text-muted">Pipeline velocity is healthy with consistent candidate flow. Minor bottleneck identified at screening stage.</p>
              
              <div className="health-funnel mt-4">
                <div className="funnel-stage">
                  <span className="stage-name">Sourced</span>
                  <div className="bar-track"><div className="bar-fill s1" style={{width: mounted ? '100%': '0%'}}></div></div>
                  <span className="stage-count">148</span>
                </div>
                <div className="funnel-stage">
                  <span className="stage-name">Screening</span>
                  <div className="bar-track"><div className="bar-fill s2" style={{width: mounted ? '75%': '0%'}}></div></div>
                  <span className="stage-count">112</span>
                </div>
                <div className="funnel-stage">
                  <span className="stage-name">Interview</span>
                  <div className="bar-track"><div className="bar-fill s3" style={{width: mounted ? '40%': '0%'}}></div></div>
                  <span className="stage-count">56</span>
                </div>
                <div className="funnel-stage">
                  <span className="stage-name">Offer</span>
                  <div className="bar-track"><div className="bar-fill s4" style={{width: mounted ? '15%': '0%'}}></div></div>
                  <span className="stage-count">18</span>
                </div>
                <div className="funnel-stage">
                  <span className="stage-name">Hired</span>
                  <div className="bar-track"><div className="bar-fill s5" style={{width: mounted ? '8%': '0%'}}></div></div>
                  <span className="stage-count">12</span>
                </div>
              </div>
            </section>
          </div>
        </main>
      </div>

      {/* Loader Overlay */}
      <div className={`loader-overlay ${!isRedirecting ? 'hidden' : ''}`}>
        <div className="spinner"></div>
        <h2>{loaderMessage}</h2>
      </div>
    </>
  );
}

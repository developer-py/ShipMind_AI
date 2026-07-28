import React, { useState, useEffect } from 'react';
import './App.css';

// ================================================
// TYPES
// ================================================
interface Document {
  document_id: string;
  filename: string;
  chunks: number;
  created_at: string;
}

interface Message {
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
}

interface Analytics {
  total_documents: number;
  total_queries: number;
  avg_response_time: number;
  recent_queries: string[];
}

const API_URL = 'http://localhost:8000';

// ================================================
// MAIN APP
// ================================================
function App() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<Document | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [activeTab, setActiveTab] = useState<'chat' | 'docs' | 'analytics'>('chat');
  const [uploadProgress, setUploadProgress] = useState('');
  const [isDragging, setIsDragging] = useState(false);

  // Documents load karo
  useEffect(() => {
    loadDocuments();
    loadAnalytics();
  }, []);

  const loadDocuments = async () => {
    try {
      const res = await fetch(`${API_URL}/api/documents`);
      const data = await res.json();
      setDocuments(data.documents || []);
    } catch (err) {
      console.error('Documents load failed:', err);
    }
  };

  const loadAnalytics = async () => {
    try {
      const res = await fetch(`${API_URL}/api/analytics`);
      const data = await res.json();
      setAnalytics(data);
    } catch (err) {
      console.error('Analytics load failed:', err);
    }
  };

  // PDF Upload
  const handleUpload = async (file: File) => {
    if (!file.name.endsWith('.pdf')) {
      alert('Sirf PDF files allowed hain!');
      return;
    }

    setIsUploading(true);
    setUploadProgress('📤 Uploading...');

    const formData = new FormData();
    formData.append('file', file);

    try {
      setUploadProgress('⚙️ Processing PDF...');
      const res = await fetch(`${API_URL}/api/upload`, {
        method: 'POST',
        body: formData,
      });
      const data = await res.json();

      if (data.success) {
        setUploadProgress(`✅ ${data.filename} ready!`);
        await loadDocuments();
        await loadAnalytics();
        setTimeout(() => setUploadProgress(''), 3000);
      }
    } catch (err) {
      setUploadProgress('❌ Upload failed!');
      setTimeout(() => setUploadProgress(''), 3000);
    } finally {
      setIsUploading(false);
    }
  };

  // Drag and Drop
  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => setIsDragging(false);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleUpload(file);
  };

  // Chat
  const sendMessage = async () => {
    if (!input.trim() || !selectedDoc || isLoading) return;

    const userMsg: Message = {
      role: 'user',
      content: input,
      timestamp: new Date().toLocaleTimeString()
    };

    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setIsLoading(true);

    // AI message placeholder
    const aiMsg: Message = {
      role: 'assistant',
      content: '',
      timestamp: new Date().toLocaleTimeString()
    };
    setMessages(prev => [...prev, aiMsg]);

    try {
      const res = await fetch(`${API_URL}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          document_id: selectedDoc.document_id,
          message: input,
        }),
      });

      const reader = res.body?.getReader();
      const decoder = new TextDecoder();
      let fullContent = '';

      if (reader) {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          const chunk = decoder.decode(value);
          fullContent += chunk;

          // Streaming update
          setMessages(prev => {
            const updated = [...prev];
            updated[updated.length - 1] = {
              ...aiMsg,
              content: fullContent
            };
            return updated;
          });
        }
      }

      await loadAnalytics();
    } catch (err) {
      setMessages(prev => {
        const updated = [...prev];
        updated[updated.length - 1] = {
          ...aiMsg,
          content: '❌ Error occurred. Please try again.'
        };
        return updated;
      });
    } finally {
      setIsLoading(false);
    }
  };

  const deleteDocument = async (docId: string) => {
    if (!window.confirm('Delete this document?')) return;
    await fetch(`${API_URL}/api/documents/${docId}`, {
      method: 'DELETE'
    });
    if (selectedDoc?.document_id === docId) {
      setSelectedDoc(null);
      setMessages([]);
    }
    await loadDocuments();
    await loadAnalytics();
  };

  return (
    <div className="app">
      {/* HEADER */}
      <header className="header">
        <div className="header-content">
          <div className="logo">
            <span className="logo-icon">🚢</span>
            <div>
              <h1>ShipMind AI</h1>
              <p>Maritime Document Intelligence</p>
            </div>
          </div>
          <nav className="nav">
            {(['chat', 'docs', 'analytics'] as const).map(tab => (
              <button
                key={tab}
                className={`nav-btn ${activeTab === tab ? 'active' : ''}`}
                onClick={() => setActiveTab(tab)}
              >
                {tab === 'chat' ? '💬 Chat' :
                  tab === 'docs' ? '📄 Documents' : '📊 Analytics'}
              </button>
            ))}
          </nav>
        </div>
      </header>

      <main className="main">
        {/* CHAT TAB */}
        {activeTab === 'chat' && (
          <div className="chat-layout">
            {/* SIDEBAR */}
            <aside className="sidebar">
              <div className="sidebar-header">
                <h2>📂 Documents</h2>
              </div>

              {/* Upload Zone */}
              <div
                className={`upload-zone ${isDragging ? 'dragging' : ''}`}
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
                onClick={() => document.getElementById('file-input')?.click()}
              >
                <input
                  id="file-input"
                  type="file"
                  accept=".pdf"
                  style={{ display: 'none' }}
                  onChange={e => {
                    const file = e.target.files?.[0];
                    if (file) handleUpload(file);
                  }}
                />
                {isUploading ? (
                  <div className="upload-progress">
                    <div className="spinner" />
                    <p>{uploadProgress}</p>
                  </div>
                ) : (
                  <>
                    <span className="upload-icon">📤</span>
                    <p>Drop PDF here or click</p>
                    <small>Normal + Scanned PDFs</small>
                  </>
                )}
              </div>

              {uploadProgress && !isUploading && (
                <div className="upload-status">{uploadProgress}</div>
              )}

              {/* Documents List */}
              <div className="doc-list">
                {documents.length === 0 ? (
                  <div className="empty-docs">
                    <p>No documents yet</p>
                    <small>Upload a PDF to start</small>
                  </div>
                ) : (
                  documents.map(doc => (
                    <div
                      key={doc.document_id}
                      className={`doc-item ${selectedDoc?.document_id === doc.document_id ? 'selected' : ''}`}
                      onClick={() => {
                        setSelectedDoc(doc);
                        setMessages([{
                          role: 'assistant',
                          content: `✅ **${doc.filename}** loaded! Ask me anything about this document.`,
                          timestamp: new Date().toLocaleTimeString()
                        }]);
                      }}
                    >
                      <div className="doc-info">
                        <span className="doc-icon">📄</span>
                        <div>
                          <p className="doc-name">{doc.filename}</p>
                          <small>{doc.chunks} chunks • {new Date(doc.created_at).toLocaleDateString()}</small>
                        </div>
                      </div>
                      <button
                        className="delete-btn"
                        onClick={e => {
                          e.stopPropagation();
                          deleteDocument(doc.document_id);
                        }}
                      >🗑️</button>
                    </div>
                  ))
                )}
              </div>
            </aside>

            {/* CHAT AREA */}
            <div className="chat-area">
              {!selectedDoc ? (
                <div className="welcome">
                  <div className="welcome-content">
                    <span className="welcome-icon">🚢</span>
                    <h2>Welcome to ShipMind AI</h2>
                    <p>Upload a maritime document and start chatting!</p>
                    <div className="features">
                      {[
                        { icon: '📄', text: 'Normal + Scanned PDFs' },
                        { icon: '🔍', text: 'Hybrid Search (Semantic + Keyword)' },
                        { icon: '⚡', text: 'Real-time Streaming' },
                        { icon: '🔒', text: 'Secure & Private' },
                      ].map((f, i) => (
                        <div key={i} className="feature-item">
                          <span>{f.icon}</span>
                          <span>{f.text}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              ) : (
                <>
                  {/* Messages */}
                  <div className="messages">
                    {messages.map((msg, i) => (
                      <div key={i} className={`message ${msg.role}`}>
                        <div className="message-avatar">
                          {msg.role === 'user' ? '👤' : '🚢'}
                        </div>
                        <div className="message-content">
                          <div className="message-bubble">
                            {msg.content || (
                              <div className="typing">
                                <span /><span /><span />
                              </div>
                            )}
                          </div>
                          <small className="message-time">
                            {msg.timestamp}
                          </small>
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* Input */}
                  <div className="chat-input-area">
                    <div className="selected-doc-badge">
                      📄 {selectedDoc.filename}
                    </div>
                    <div className="input-row">
                      <input
                        type="text"
                        value={input}
                        onChange={e => setInput(e.target.value)}
                        onKeyDown={e => {
                          if (e.key === 'Enter' && !e.shiftKey) {
                            e.preventDefault();
                            sendMessage();
                          }
                        }}
                        placeholder="Ask about this document..."
                        disabled={isLoading}
                        className="chat-input"
                      />
                      <button
                        onClick={sendMessage}
                        disabled={isLoading || !input.trim()}
                        className="send-btn"
                      >
                        {isLoading ? '⏳' : '➤'}
                      </button>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        )}

        {/* DOCUMENTS TAB */}
        {activeTab === 'docs' && (
          <div className="docs-tab">
            <div className="docs-header">
              <h2>📄 All Documents</h2>
              <span className="badge">{documents.length} files</span>
            </div>
            <div className="docs-grid">
              {documents.map(doc => (
                <div key={doc.document_id} className="doc-card">
                  <div className="doc-card-icon">📄</div>
                  <h3>{doc.filename}</h3>
                  <div className="doc-card-meta">
                    <span>🧩 {doc.chunks} chunks</span>
                    <span>📅 {new Date(doc.created_at).toLocaleDateString()}</span>
                    <span>🆔 {doc.document_id}</span>
                  </div>
                  <div className="doc-card-actions">
                    <button
                      className="btn-primary"
                      onClick={() => {
                        setSelectedDoc(doc);
                        setActiveTab('chat');
                        setMessages([{
                          role: 'assistant',
                          content: `✅ **${doc.filename}** loaded!`,
                          timestamp: new Date().toLocaleTimeString()
                        }]);
                      }}
                    >
                      💬 Chat
                    </button>
                    <button
                      className="btn-danger"
                      onClick={() => deleteDocument(doc.document_id)}
                    >
                      🗑️ Delete
                    </button>
                  </div>
                </div>
              ))}
              {documents.length === 0 && (
                <div className="empty-state">
                  <p>📭 No documents uploaded yet</p>
                  <small>Go to Chat tab and upload a PDF</small>
                </div>
              )}
            </div>
          </div>
        )}

        {/* ANALYTICS TAB */}
        {activeTab === 'analytics' && (
          <div className="analytics-tab">
            <h2>📊 Analytics Dashboard</h2>
            {analytics && (
              <>
                <div className="stats-grid">
                  {[
                    { label: 'Total Documents', value: analytics.total_documents, icon: '📄' },
                    { label: 'Total Queries', value: analytics.total_queries, icon: '💬' },
                    { label: 'Avg Response (s)', value: analytics.avg_response_time.toFixed(2), icon: '⚡' },
                    { label: 'AI Model', value: 'LLaMA 70B', icon: '🤖' },
                  ].map((stat, i) => (
                    <div key={i} className="stat-card">
                      <span className="stat-icon">{stat.icon}</span>
                      <div>
                        <p className="stat-value">{stat.value}</p>
                        <p className="stat-label">{stat.label}</p>
                      </div>
                    </div>
                  ))}
                </div>

                <div className="recent-queries">
                  <h3>🕐 Recent Queries</h3>
                  {analytics.recent_queries.length === 0 ? (
                    <p className="empty-text">No queries yet</p>
                  ) : (
                    <div className="query-list">
                      {analytics.recent_queries.map((q, i) => (
                        <div key={i} className="query-item">
                          <span className="query-num">{i + 1}</span>
                          <span className="query-text">{q}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="tech-stack">
                  <h3>🛠️ Tech Stack</h3>
                  <div className="tech-grid">
                    {[
                      'FastAPI', 'React', 'LangChain',
                      'pgvector', 'ChromaDB', 'Groq LLaMA 70B',
                      'HuggingFace', 'Docker', 'Railway'
                    ].map((tech, i) => (
                      <span key={i} className="tech-badge">{tech}</span>
                    ))}
                  </div>
                </div>
              </>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
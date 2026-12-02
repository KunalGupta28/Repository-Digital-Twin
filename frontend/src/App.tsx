import React, { useState, useEffect, useRef } from "react";
import cytoscape from "cytoscape";

const API_BASE = import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? "http://localhost:8000" : "");

interface GraphElement {
  data: {
    id: string;
    label?: string;
    source?: string;
    target?: string;
    type?: string;
  };
}

interface LLMResponse {
  answer: string;
  evidence: string[];
  affected_files: string[];
  affected_tests: string[];
  risk_score: number;
  confidence: number;
}

export default function App() {
  const [question, setQuestion] = useState("What breaks if I change Command.main?");
  const [loading, setLoading] = useState(false);
  const [indexing, setIndexing] = useState(false);
  const [indexStatus, setIndexStatus] = useState("Idle");
  
  // API responses
  const [llmResult, setLlmResult] = useState<LLMResponse | null>(null);
  const [graphElements, setGraphElements] = useState<GraphElement[]>([]);
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const [nodeImpact, setNodeImpact] = useState<any>(null);
  
  // Custom overlays
  const [showOwnership, setShowOwnership] = useState(false);

  // Time-travel / Timeline States
  const [currentTargetNode, setCurrentTargetNode] = useState<string | null>(null);
  const [commits, setCommits] = useState<any[]>([]);
  const [currentCommitIndex, setCurrentCommitIndex] = useState<number>(-1);

  // Architecture explainer states
  const [archExplanation, setArchExplanation] = useState<string | null>(null);
  const [fetchingArch, setFetchingArch] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<cytoscape.Core | null>(null);

  // Helper to color nodes based on developer name hashing
  const getDevColor = (name: string) => {
    if (!name || name === "None") return "#4B5563"; // Default Gray
    let hash = 0;
    for (let i = 0; i < name.length; i++) {
      hash = name.charCodeAt(i) + ((hash << 5) - hash);
    }
    const h = Math.abs(hash) % 360;
    return `hsl(${h}, 70%, 45%)`;
  };

  // Fetch commits on mount
  useEffect(() => {
    const fetchCommits = async () => {
      try {
        const res = await fetch(`${API_BASE}/api/commits`);
        const data = await res.json();
        if (data.commits && data.commits.length > 0) {
          setCommits(data.commits);
          setCurrentCommitIndex(data.commits.length - 1); // latest commit index by default
        }
      } catch (e) {
        console.error("Failed to load commits timeline list: ", e);
      }
    };
    fetchCommits();
  }, []);

  // Default initial elements to show on load (mock dependency chain)
  useEffect(() => {
    if (graphElements.length === 0) {
      setGraphElements([
        { data: { id: "core.py", label: "core.py", type: "File" } },
        { data: { id: "core.py::Command", label: "Command", type: "Class" } },
        { data: { id: "core.py::Command.main", label: "main", type: "Function" } },
        { data: { id: "decorators.py::command", label: "command()", type: "Function" } },
        { data: { id: "core.py::Command.main-calls-core.py::Command.parse_args", source: "core.py::Command.main", target: "core.py::Command", label: "CALLS" } }
      ]);
    }
  }, []);

  // Initialize/rebuild Cytoscape graph canvas
  useEffect(() => {
    if (!containerRef.current || graphElements.length === 0) return;

    // Destruct older instance
    if (cyRef.current) {
      cyRef.current.destroy();
    }

    const cy = cytoscape({
      container: containerRef.current,
      elements: graphElements,
      style: [
        {
          selector: "node",
          style: {
            "background-color": (ele: any) => {
              if (showOwnership) {
                const owner = ele.data("primary_owner");
                return getDevColor(owner);
              }
              const type = ele.data("type");
              if (type === "File") return "#4B5563"; // Gray
              if (type === "Class") return "#8B5CF6"; // Purple
              if (type === "Function") return "#0D9488"; // Teal
              if (type === "Developer") return "#F59E0B"; // Amber
              if (type === "Commit") return "#EF4444"; // Coral
              if (type === "Test") return "#10B981"; // Green
              return "#9CA3AF";
            },
            "label": "data(label)",
            "color": "#F3F4F6",
            "font-size": "11px",
            "font-family": "monospace",
            "text-valign": "center",
            "text-halign": "center",
            "width": "65px",
            "height": "65px",
            "border-width": "2px",
            "border-color": "#1F2937"
          }
        },
        {
          selector: "edge",
          style: {
            "width": 2,
            "line-color": "#374151",
            "target-arrow-color": "#374151",
            "target-arrow-shape": "triangle",
            "curve-style": "bezier",
            "label": "data(label)",
            "font-size": "9px",
            "font-family": "monospace",
            "color": "#9CA3AF",
            "text-background-opacity": 0.7,
            "text-background-color": "#111827",
            "text-background-padding": "2px"
          }
        }
      ],
      layout: {
        name: "cose",
        animate: true,
        nodeRepulsion: () => 8000,
        idealEdgeLength: () => 100
      }
    });

    cy.on("tap", "node", (evt) => {
      const node = evt.target;
      setSelectedNode(node.id());
      setCurrentTargetNode(node.id());
      fetchNodeImpact(node.id());
      setArchExplanation(null); // Clear rationale on node switch
    });

    cyRef.current = cy;
  }, [graphElements, showOwnership]);

  // Handle Search Query submit
  const handleQuery = async () => {
    setLoading(true);
    setLlmResult(null);
    try {
      const res = await fetch(`${API_BASE}/api/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question })
      });
      const data = await res.json();
      setLlmResult(data);

      // Try to fetch subgraph around the matched node from payload files
      if (data.affected_files && data.affected_files.length > 0) {
        const fileMatch = data.affected_files[0];
        setCurrentTargetNode(fileMatch);
        fetchSubgraph(fileMatch);
      }
    } catch (e) {
      console.error("Query failed: ", e);
    } finally {
      setLoading(false);
    }
  };

  // Fetch Subgraph for visualization
  const fetchSubgraph = async (nodeId: string, commitHash?: string) => {
    try {
      let url = `${API_BASE}/api/graph/${encodeURIComponent(nodeId)}?depth=2`;
      if (commitHash) {
        url += `&commit_hash=${encodeURIComponent(commitHash)}`;
      }
      const res = await fetch(url);
      const data = await res.json();
      if (data.elements) {
        setGraphElements(data.elements);
      }
    } catch (e) {
      console.error("Failed to load subgraph: ", e);
    }
  };

  // Fetch specific node blast radius risk report
  const fetchNodeImpact = async (nodeId: string) => {
    try {
      const res = await fetch(`${API_BASE}/api/impact/${encodeURIComponent(nodeId)}`);
      const data = await res.json();
      setNodeImpact(data);
    } catch (e) {
      console.error("Failed to fetch node impact: ", e);
    }
  };

  // Fetch LLM-based architecture explanation
  const handleExplainArchitecture = async () => {
    if (!selectedNode) return;
    setFetchingArch(true);
    setArchExplanation(null);
    try {
      const res = await fetch(`${API_BASE}/api/architecture/${encodeURIComponent(selectedNode)}`);
      const data = await res.json();
      if (res.status === 200 && data.explanation) {
        setArchExplanation(data.explanation);
      } else {
        setArchExplanation("Failed to generate architectural explanation: " + (data.detail || "Unknown error"));
      }
    } catch (e) {
      console.error("Failed to generate explanation: ", e);
      setArchExplanation("Network error generating explanation.");
    } finally {
      setFetchingArch(false);
    }
  };

  // Trigger codebase indexing
  const triggerIndexing = async () => {
    setIndexing(true);
    setIndexStatus("Running...");
    try {
      await fetch(`${API_BASE}/api/index`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ repo_path: "reference/click" })
      });
      setIndexStatus("Indexing Started (Check console logs)");
    } catch (e) {
      setIndexStatus("Failed to start indexing.");
    } finally {
      setIndexing(false);
    }
  };

  return (
    <div style={styles.container}>
      {/* Navbar Header */}
      <header style={styles.header}>
        <div style={styles.logoGroup}>
          <span style={styles.logo}>RDT</span>
          <span style={styles.title}>Repository Digital Twin Dashboard</span>
        </div>
        <div style={styles.indexerGroup}>
          <button style={styles.indexBtn} onClick={triggerIndexing} disabled={indexing}>
            {indexing ? "Triggering..." : "Re-Index Repository"}
          </button>
          <span style={styles.statusLabel}>Status: {indexStatus}</span>
        </div>
      </header>

      {/* Query input Searchbar */}
      <section style={styles.searchBar}>
        <input
          style={styles.searchInput}
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a question about Click's architecture (e.g. What breaks if I change Command.main?)"
        />
        <button style={styles.searchBtn} onClick={handleQuery} disabled={loading}>
          {loading ? "Searching..." : "Ask Platform"}
        </button>
      </section>

      {/* Main Panes layout */}
      <div style={styles.contentBody}>
        {/* Left Canvas - Cytoscape.js */}
        <div style={styles.canvasContainer}>
          <div style={styles.canvasLegend}>
            <strong>Graph Legend:</strong>
            <span style={{ ...styles.legendItem, borderLeftColor: "#4B5563" }}>File (Gray)</span>
            <span style={{ ...styles.legendItem, borderLeftColor: "#8B5CF6" }}>Class (Purple)</span>
            <span style={{ ...styles.legendItem, borderLeftColor: "#0D9488" }}>Function (Teal)</span>
            <span style={{ ...styles.legendItem, borderLeftColor: "#EF4444" }}>Commit (Coral)</span>
            <span style={{ ...styles.legendItem, borderLeftColor: "#10B981" }}>Test (Green)</span>
            <div style={{ marginTop: "8px", borderTop: "1px solid #374151", paddingTop: "8px" }}>
              <label style={{ display: "flex", alignItems: "center", gap: "6px", cursor: "pointer", color: "#F59E0B" }}>
                <input
                  type="checkbox"
                  checked={showOwnership}
                  onChange={(e) => setShowOwnership(e.target.checked)}
                  style={{ cursor: "pointer" }}
                />
                Developer Overlay
              </label>
            </div>
          </div>
          
          <div ref={containerRef} style={styles.canvas} />

          {/* Time-Travel Debugging Timeline Slider */}
          {commits.length > 0 && (
            <div style={styles.sliderContainer}>
              <div style={styles.sliderLabelGroup}>
                <span style={styles.sliderLabelTitle}>Time-Travel Debugging:</span>
                <span style={styles.sliderLabelVal}>
                  Commit {currentCommitIndex + 1}/{commits.length}: <code style={styles.commitCode}>{commits[currentCommitIndex]?.id}</code> - {commits[currentCommitIndex]?.message} ({new Date(commits[currentCommitIndex]?.timestamp).toLocaleDateString()})
                </span>
              </div>
              <input
                type="range"
                min="0"
                max={commits.length - 1}
                value={currentCommitIndex}
                onChange={(e) => {
                  const idx = parseInt(e.target.value);
                  setCurrentCommitIndex(idx);
                  const hash = commits[idx].id;
                  if (currentTargetNode) {
                    fetchSubgraph(currentTargetNode, hash);
                  }
                }}
                style={styles.slider}
              />
            </div>
          )}
        </div>

        {/* Right Info Panels */}
        <div style={styles.detailsPanel}>
          {loading && <div style={styles.loader}>Analyzing codebase structural paths...</div>}

          {/* Section A: LLM Intelligence Answer Report */}
          {llmResult && (
            <div style={styles.card}>
              <h3 style={styles.cardTitle}>Intelligence Explanation</h3>
              <p style={styles.answerText}>{llmResult.answer}</p>
              
              <div style={styles.metricsGroup}>
                <div style={styles.metricCard}>
                  <div style={styles.metricVal}>{Math.round(llmResult.risk_score * 100)}%</div>
                  <div style={styles.metricLabel}>Risk Score</div>
                </div>
                <div style={styles.metricCard}>
                  <div style={styles.metricVal}>{Math.round(llmResult.confidence * 100)}%</div>
                  <div style={styles.metricLabel}>Confidence</div>
                </div>
              </div>

              <h4 style={styles.sectionHeading}>Evidence Paths</h4>
              <ul style={styles.list}>
                {llmResult.evidence.map((ev, idx) => (
                  <li key={idx} style={styles.codeItem}>{ev}</li>
                ))}
              </ul>

              <h4 style={styles.sectionHeading}>Affected files</h4>
              <div style={styles.badgeGroup}>
                {llmResult.affected_files.map((f, idx) => (
                  <span key={idx} style={styles.fileBadge}>{f}</span>
                ))}
              </div>

              <h4 style={styles.sectionHeading}>Recommended test files to run</h4>
              <div style={styles.badgeGroup}>
                {llmResult.affected_tests.map((t, idx) => (
                  <span key={idx} style={styles.testBadge}>{t}</span>
                ))}
              </div>
            </div>
          )}

          {/* Section B: Single Node Click details */}
          {selectedNode && (
            <div style={styles.card}>
              <h3 style={styles.cardTitle}>Node Properties Details</h3>
              <div style={styles.codeBlock}>{selectedNode}</div>
              {nodeImpact ? (
                <div>
                  <div style={styles.impactMetric}>
                    <strong>Primary Developer:</strong> <span style={{ color: "#F59E0B", fontWeight: 600 }}>{nodeImpact.primary_owner}</span> {nodeImpact.owner_percentage > 0 && `(Weight: ${Math.round(nodeImpact.owner_percentage * 100)}%)`}
                  </div>
                  <div style={styles.impactMetric}>
                    <strong>Calculated Risk Score:</strong> {Math.round(nodeImpact.risk_score * 100)}%
                  </div>

                  <div style={{ marginBottom: "15px" }}>
                    <button style={styles.explainBtn} onClick={handleExplainArchitecture} disabled={fetchingArch}>
                      {fetchingArch ? "Analyzing Codebase..." : "Explain Architecture (LLM)"}
                    </button>
                  </div>

                  {archExplanation && (
                    <div style={styles.archPanel}>
                      <h4 style={styles.sectionHeading}>Design & Historical Rationale</h4>
                      <div style={styles.archExplanationText}>
                        {archExplanation}
                      </div>
                    </div>
                  )}

                  <strong>Static Callers / Blast Radius:</strong>
                  <ul style={styles.list}>
                    {nodeImpact.affected_functions.length > 0 ? (
                      nodeImpact.affected_functions.map((fn: string, idx: number) => (
                        <li key={idx} style={styles.codeItem}>{fn}</li>
                      ))
                    ) : (
                      <li style={styles.listItem}>No static callers detected (Leaf Node).</li>
                    )}
                  </ul>
                  
                  <strong>Covered Tests:</strong>
                  <div style={styles.badgeGroup}>
                    {nodeImpact.affected_tests.map((test: string, idx: number) => (
                      <span key={idx} style={styles.testBadge}>{test}</span>
                    ))}
                  </div>
                </div>
              ) : (
                <div>Fetching impact analytics...</div>
              )}
            </div>
          )}

          {!llmResult && !selectedNode && !loading && (
            <div style={styles.emptyState}>
              <p>Type a question above or click any node in the graph to visualize the change blast radius.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// Inline CSS for clean visual dark theme (glassmorphism/IDE styles)
const styles: Record<string, React.CSSProperties> = {
  container: {
    display: "flex",
    flexDirection: "column",
    height: "100vh",
    width: "100vw",
    backgroundColor: "#0F1115",
    color: "#F3F4F6",
    fontFamily: "Inter, system-ui, sans-serif"
  },
  header: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    padding: "10px 20px",
    backgroundColor: "#161A20",
    borderBottom: "1px solid #1F2937"
  },
  logoGroup: {
    display: "flex",
    alignItems: "center",
    gap: "10px"
  },
  logo: {
    backgroundColor: "#0D9488",
    color: "#FFFFFF",
    padding: "4px 8px",
    fontWeight: "bold",
    borderRadius: "4px",
    fontFamily: "monospace"
  },
  title: {
    fontSize: "15px",
    fontWeight: 600,
    color: "#F3F4F6"
  },
  indexerGroup: {
    display: "flex",
    alignItems: "center",
    gap: "15px"
  },
  indexBtn: {
    backgroundColor: "#1F2937",
    border: "1px solid #374151",
    color: "#F3F4F6",
    padding: "6px 12px",
    borderRadius: "4px",
    cursor: "pointer",
    fontSize: "12px",
    fontWeight: "500"
  },
  statusLabel: {
    fontSize: "12px",
    color: "#9CA3AF"
  },
  searchBar: {
    display: "flex",
    padding: "15px 20px",
    gap: "10px",
    backgroundColor: "#111827",
    borderBottom: "1px solid #1F2937"
  },
  searchInput: {
    flex: 1,
    backgroundColor: "#1F2937",
    border: "1px solid #374151",
    borderRadius: "4px",
    color: "#F3F4F6",
    padding: "8px 12px",
    fontSize: "14px",
    outline: "none",
    fontFamily: "monospace"
  },
  searchBtn: {
    backgroundColor: "#0D9488",
    border: "none",
    borderRadius: "4px",
    color: "#FFFFFF",
    padding: "8px 16px",
    cursor: "pointer",
    fontWeight: 600,
    fontSize: "14px"
  },
  contentBody: {
    display: "flex",
    flex: 1,
    overflow: "hidden"
  },
  canvasContainer: {
    flex: 2,
    position: "relative",
    borderRight: "1px solid #1F2937"
  },
  canvas: {
    width: "100%",
    height: "100%"
  },
  canvasLegend: {
    position: "absolute",
    top: "10px",
    left: "10px",
    zIndex: 10,
    backgroundColor: "rgba(17, 24, 39, 0.85)",
    border: "1px solid #1F2937",
    borderRadius: "4px",
    padding: "8px 12px",
    display: "flex",
    flexDirection: "column",
    gap: "5px",
    fontSize: "11px"
  },
  legendItem: {
    paddingLeft: "6px",
    borderLeftWidth: "4px",
    borderLeftStyle: "solid"
  },
  detailsPanel: {
    flex: 1.2,
    padding: "20px",
    overflowY: "auto",
    backgroundColor: "#0F1115",
    display: "flex",
    flexDirection: "column",
    gap: "20px"
  },
  emptyState: {
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    height: "100%",
    color: "#6B7280",
    textAlign: "center",
    padding: "40px",
    fontSize: "13px"
  },
  card: {
    backgroundColor: "#161A20",
    border: "1px solid #1F2937",
    borderRadius: "6px",
    padding: "15px",
    boxShadow: "0 4px 6px -1px rgba(0,0,0,0.1)"
  },
  cardTitle: {
    fontSize: "14px",
    fontWeight: 600,
    color: "#0D9488",
    marginBottom: "10px",
    borderBottom: "1px solid #1F2937",
    paddingBottom: "5px"
  },
  answerText: {
    fontSize: "13px",
    lineHeight: "1.6",
    color: "#E5E7EB",
    marginBottom: "15px"
  },
  metricsGroup: {
    display: "flex",
    gap: "10px",
    marginBottom: "15px"
  },
  metricCard: {
    flex: 1,
    backgroundColor: "#1F2937",
    borderRadius: "4px",
    padding: "10px",
    textAlign: "center",
    border: "1px solid #374151"
  },
  metricVal: {
    fontSize: "20px",
    fontWeight: "bold",
    color: "#F59E0B"
  },
  metricLabel: {
    fontSize: "10px",
    color: "#9CA3AF"
  },
  sectionHeading: {
    fontSize: "11px",
    textTransform: "uppercase",
    color: "#9CA3AF",
    letterSpacing: "0.5px",
    margin: "15px 0 5px 0"
  },
  list: {
    paddingLeft: "15px",
    margin: "5px 0 10px 0",
    fontSize: "12px"
  },
  listItem: {
    marginBottom: "4px",
    color: "#9CA3AF"
  },
  codeItem: {
    fontFamily: "monospace",
    fontSize: "11px",
    backgroundColor: "#111827",
    padding: "2px 6px",
    borderRadius: "3px",
    color: "#D1D5DB",
    marginBottom: "4px",
    wordBreak: "break-all"
  },
  codeBlock: {
    fontFamily: "monospace",
    fontSize: "11px",
    backgroundColor: "#111827",
    padding: "8px 12px",
    borderRadius: "4px",
    color: "#10B981",
    marginBottom: "15px",
    wordBreak: "break-all"
  },
  badgeGroup: {
    display: "flex",
    flexWrap: "wrap",
    gap: "5px",
    marginTop: "5px"
  },
  fileBadge: {
    fontFamily: "monospace",
    fontSize: "10px",
    backgroundColor: "#374151",
    color: "#F3F4F6",
    padding: "3px 6px",
    borderRadius: "3px"
  },
  testBadge: {
    fontFamily: "monospace",
    fontSize: "10px",
    backgroundColor: "#065F46",
    color: "#A7F3D0",
    padding: "3px 6px",
    borderRadius: "3px"
  },
  impactMetric: {
    fontSize: "13px",
    marginBottom: "15px"
  },
  loader: {
    textAlign: "center",
    color: "#9CA3AF",
    fontSize: "13px",
    padding: "20px"
  },
  sliderContainer: {
    position: "absolute",
    bottom: "20px",
    left: "20px",
    right: "20px",
    zIndex: 10,
    backgroundColor: "rgba(17, 24, 39, 0.9)",
    border: "1px solid #374151",
    borderRadius: "6px",
    padding: "12px 16px",
    display: "flex",
    flexDirection: "column",
    gap: "8px",
    boxShadow: "0 10px 15px -3px rgba(0, 0, 0, 0.3)"
  },
  sliderLabelGroup: {
    display: "flex",
    justifyContent: "space-between",
    fontSize: "11px",
    color: "#9CA3AF",
    fontFamily: "monospace"
  },
  sliderLabelTitle: {
    color: "#0D9488",
    fontWeight: "bold"
  },
  sliderLabelVal: {
    color: "#F3F4F6"
  },
  commitCode: {
    backgroundColor: "#1F2937",
    color: "#10B981",
    padding: "2px 4px",
    borderRadius: "3px",
    fontWeight: "bold"
  },
  slider: {
    width: "100%",
    cursor: "pointer",
    accentColor: "#0D9488"
  },
  explainBtn: {
    width: "100%",
    backgroundColor: "#0D9488",
    border: "none",
    borderRadius: "4px",
    color: "#FFFFFF",
    padding: "8px 12px",
    cursor: "pointer",
    fontWeight: 600,
    fontSize: "12px",
    transition: "background-color 0.2s"
  },
  archPanel: {
    backgroundColor: "#111827",
    border: "1px solid #1F2937",
    borderRadius: "4px",
    padding: "10px",
    marginBottom: "15px"
  },
  archExplanationText: {
    fontSize: "12px",
    lineHeight: "1.5",
    color: "#D1D5DB",
    whiteSpace: "pre-wrap",
    maxHeight: "250px",
    overflowY: "auto",
    paddingRight: "5px"
  }
};

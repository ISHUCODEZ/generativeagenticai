"use client";

import React, { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import * as TWEEN from "@tweenjs/tween.js";
import { LineSegmentsGeometry } from "three/examples/jsm/lines/LineSegmentsGeometry.js";
import { LineMaterial } from "three/examples/jsm/lines/LineMaterial.js";
import { LineSegments2 } from "three/examples/jsm/lines/LineSegments2.js";
import { LineGeometry } from "three/examples/jsm/lines/LineGeometry.js";
import { Line2 } from "three/examples/jsm/lines/Line2.js";

interface StatusData {
  master_db: { total_logs: number };
  resume_db: { screened_resumes: number };
  candidate_db: { candidates_in_queue: number };
  responder_db: { total_responders: number };
  selected_db: { selected_candidates: number };
}

export default function Pipeline3D() {
  const mountRef = useRef<HTMLDivElement>(null);
  const [loading, setLoading] = useState(true);
  
  // App & Automation Status
  const [automationRunning, setAutomationRunning] = useState(true);

  // Agent & DB Interaction States
  const [selectedAgent, setSelectedAgent] = useState<string | null>(null);
  const [selectedDb, setSelectedDb] = useState<string | null>(null);
  const [agentLogs, setAgentLogs] = useState<any[]>([]);
  const [dbData, setDbData] = useState<any[]>([]);
  const [jobDescription, setJobDescription] = useState("");
  const [numResumes, setNumResumes] = useState(10);
  const [hrPrompt, setHrPrompt] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Agent 0 Chat State
  const [agent0ChatMsgs, setAgent0ChatMsgs] = useState<{ role: string, content: string }[]>([
    { role: "assistant", content: "Hello HR. I am Agent 0, the Pipeline Monitor. How can I assist you with the live data today?" }
  ]);
  const [agent0Input, setAgent0Input] = useState("");
  const [isAgent0Typing, setIsAgent0Typing] = useState(false);

  // Extract variables out to prevent react state closure loops in animation
  const statusRef = useRef<StatusData | null>(null);
  const backendBaseUrl =
    process.env.NEXT_PUBLIC_BACKEND_URL?.replace(/\/+$/, "") || "http://localhost:5000";

  useEffect(() => {
    if (!mountRef.current) return;
    setLoading(false);

    // Three.js SCENE INIT
    const currentMount = mountRef.current;

    // Cleanup previous children if HMR fires
    while (currentMount.firstChild) {
      currentMount.removeChild(currentMount.firstChild);
    }

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x050505);

    const camera = new THREE.PerspectiveCamera(
      40,
      window.innerWidth / window.innerHeight,
      0.1,
      1000
    );
    // Adjusted initial camera position to give a "google earth" from space starting view
    camera.position.set(0, -10, 45);
    camera.lookAt(0, 0, 0);

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(window.innerWidth, window.innerHeight);
    currentMount.appendChild(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.05;
    controls.maxDistance = 150;
    controls.minDistance = 5;
    controls.autoRotate = false; // Stop the slow rotation of the entire pipeline view
    controls.autoRotateSpeed = 0.5;

    const ambientLight = new THREE.AmbientLight(0xffffff, 0.4);
    scene.add(ambientLight);

    const pointLight = new THREE.PointLight(0xffffff, 1.5);
    pointLight.position.set(0, 10, 20);
    scene.add(pointLight);

    const nodes: {
      [key: string]: {
        mesh: THREE.Mesh;
        type: string;
        material: THREE.MeshPhongMaterial;
        label: HTMLDivElement;
        outlineColor: number;
        baseY: number;
      };
    } = {};

    const colors = {
      agent: 0x121212, // Visually black for Agents
      db: 0x121212, // Visually black for DB core
      line: 0x333333,
      dbGlow: 0xff0000, // DB Glow
    };

    const containerStyle = `
      position: absolute;
      color: #ffffff;
      font-size: 11px;
      text-align: center;
      width: 120px;
      margin-left: -60px;
      pointer-events: none;
      text-shadow: 0 0 5px #000, 0 0 10px #000;
      opacity: 0.9;
      transition: color 0.3s, text-shadow 0.3s;
      font-family: 'Inter', sans-serif;
      z-index: 10;
    `;
    const titleStyle = `font-size: 13px; color: #66fcf1; display: block; margin-bottom: 2px; font-weight: bold;`;

    // DOM Container for Labels
    const labelsContainer = document.createElement("div");
    labelsContainer.style.position = "absolute";
    labelsContainer.style.top = "0";
    labelsContainer.style.left = "0";
    labelsContainer.style.pointerEvents = "none";
    currentMount.appendChild(labelsContainer);

    function createNode(id: string, type: string, x: number, y: number, z: number, title: string, subtitle: string, outlineColor?: number) {
      const material = new THREE.MeshPhongMaterial({
        color: 0x121212, // All models pure black core
        emissive: 0x000000,
        shininess: type === "agent" ? 100 : 30,
        specular: type === "agent" ? (outlineColor || 0xffffff) : 0x222222,
      });

      let mainObject = new THREE.Group();

      if (type === "agent") {
        const edgeColor = outlineColor || 0xffffff;
        const agentEdgeMat = new LineMaterial({
          color: edgeColor,
          linewidth: 4,
          resolution: new THREE.Vector2(window.innerWidth, window.innerHeight)
        });

        const addPart = (geo: THREE.BufferGeometry, posY: number) => {
          const mesh = new THREE.Mesh(geo, material);
          mesh.position.y = posY;
          mainObject.add(mesh);

          const edgeGeo = new THREE.EdgesGeometry(geo, 15);
          const lineGeo = new LineSegmentsGeometry();
          lineGeo.setPositions(edgeGeo.attributes.position.array as Float32Array);
          const edge = new LineSegments2(lineGeo, agentEdgeMat);
          edge.position.y = posY;
          edge.scale.set(1.02, 1.02, 1.02);
          mainObject.add(edge);
        };

        const addFacePart = (geo: THREE.BufferGeometry, posX: number, posY: number, posZ: number) => {
          const mesh = new THREE.Mesh(geo, material);
          mesh.position.set(posX, posY, posZ);
          mesh.rotation.x = Math.PI / 2; // Face outward
          mainObject.add(mesh);

          const edgeGeo = new THREE.EdgesGeometry(geo, 15);
          const lineGeo = new LineSegmentsGeometry();
          lineGeo.setPositions(edgeGeo.attributes.position.array as Float32Array);
          const edge = new LineSegments2(lineGeo, agentEdgeMat);
          edge.position.set(posX, posY, posZ);
          edge.rotation.x = Math.PI / 2;
          edge.scale.set(1.02, 1.02, 1.02);
          mainObject.add(edge);
        };

        // Head
        addPart(new THREE.BoxGeometry(1.6, 1.0, 1.2), 0.5);
        // Body
        addPart(new THREE.BoxGeometry(1.4, 0.6, 1.1), -0.6);
        // Neck 
        addPart(new THREE.CylinderGeometry(0.2, 0.2, 0.4, 16), -0.1);
        // Antenna stick
        addPart(new THREE.CylinderGeometry(0.05, 0.05, 0.6, 8), 1.3);
        // Antenna ball
        addPart(new THREE.SphereGeometry(0.15, 16, 16), 1.6);

        // Eyes
        addFacePart(new THREE.CylinderGeometry(0.2, 0.2, 0.1, 16), -0.3, 0.5, 0.6);
        addFacePart(new THREE.CylinderGeometry(0.2, 0.2, 0.1, 16), 0.3, 0.5, 0.6);

        // Buttons
        addFacePart(new THREE.CylinderGeometry(0.08, 0.08, 0.1, 16), -0.3, -0.6, 0.55);
        addFacePart(new THREE.CylinderGeometry(0.08, 0.08, 0.1, 16), 0.0, -0.6, 0.55);
        addFacePart(new THREE.CylinderGeometry(0.08, 0.08, 0.1, 16), 0.3, -0.6, 0.55);

      } else {
        const radius = 1.0;
        // 1. Made the cylinders longer in height (0.8 instead of 0.6)
        const discHeight = 0.85;
        const totalHeight = discHeight * 3;

        // Use modern LineMaterial for thick pixel borders
        const edgeMat = new LineMaterial({
          color: 0xff0000,
          linewidth: 6, // Thick 6px borders
          resolution: new THREE.Vector2(window.innerWidth, window.innerHeight)
        });

        for (let i = 0; i < 3; i++) {
          const discGeo = new THREE.CylinderGeometry(radius, radius, discHeight, 32);
          const disc = new THREE.Mesh(discGeo, material);
          const yPos = -totalHeight / 2 + discHeight / 2 + i * discHeight;
          disc.position.y = yPos;
          mainObject.add(disc);

          // Used a threshold angle of 15 degrees to completely hide all internal segment lines!
          // This keeps only the crisp top, bottom, and outer silhouette edge rings
          const edgeGeo = new THREE.EdgesGeometry(discGeo, 15);

          const lineGeo = new LineSegmentsGeometry();
          lineGeo.setPositions(edgeGeo.attributes.position.array as Float32Array);

          const edge = new LineSegments2(lineGeo, edgeMat);
          edge.position.y = yPos;

          // Scale up the edge slightly so it wraps the geometric box, ensuring the borders appear punchy
          edge.scale.set(1.02, 1.02, 1.02);
          mainObject.add(edge);
        }
        mainObject.rotation.x = 0.15; // Slight tilt for aesthetics
      }

      mainObject.position.set(x, y, z);
      scene.add(mainObject);

      const label = document.createElement("div");
      label.style.cssText = containerStyle;
      label.innerHTML = `<b style="${titleStyle}">${title}</b>${subtitle}`;
      labelsContainer.appendChild(label);

      nodes[id] = { mesh: mainObject as any, type, material, label, outlineColor: outlineColor || colors.dbGlow, baseY: y };
    }

    // Architecture 
    createNode("db_master", "db", 0, 10, -20, "Master.dB", "Event Logs");
    createNode("agent0", "agent", 0, 8, -5, "Agent 0", "HR Monitor", 0xffffff); // White

    const spacing = 8.5; // Spread farther apart!
    const startX = -29.75; // Adjust start to center pipeline properly

    createNode("agent1", "agent", startX, -3, 10, "Agent 1", "Screener", 0x3b82f6); // Blue
    createNode("db_resume", "db", startX + spacing * 1, -3, -10, "Resume.dB", "Queue");
    createNode("agent2", "agent", startX + spacing * 2, -3, 10, "Agent 2", "Extractor", 0xeab308); // Yellow
    createNode("db_candidate", "db", startX + spacing * 3, -3, -10, "Candidate.dB", "Queue");
    createNode("agent3", "agent", startX + spacing * 4, -3, 10, "Agent 3", "Outreach", 0x22c55e); // Green
    createNode("db_responder", "db", startX + spacing * 5, -3, -10, "Responder.dB", "Queue");
    createNode("agent4", "agent", startX + spacing * 6, -3, 10, "Agent 4", "Interviewer", 0xef4444); // Red
    createNode("db_selected", "db", startX + spacing * 7, -3, -10, "Selected.dB", "Hired");

    const wires: {
      line: Line2;
      id1: string;
      id2: string;
      baseMaterial: LineMaterial;
    }[] = [];

    function connectNodes(id1: string, id2: string) {
      const p1 = nodes[id1].mesh.position;
      const p2 = nodes[id2].mesh.position;
      const points = [];

      if (id1 === "db_master" || id2 === "db_master") {
        // Curve upwards and backwards to master DB
        // Account for any dynamic Y-axis displacement on the databases directly
        const dbMeshHeightOffset = id1 === "db_master" ? (p1.y) : (p2.y);

        const curve = new THREE.CatmullRomCurve3([
          new THREE.Vector3(p1.x, p1.y, p1.z),
          new THREE.Vector3(p1.x * 0.5, Math.max(p1.y, p2.y) + (Math.abs(p2.y - p1.y) * 0.2), p1.z * 0.5 + p2.z * 0.5),
          new THREE.Vector3(p2.x, p2.y, p2.z)
        ]);
        const pts = curve.getPoints(20);
        pts.forEach((p) => points.push(p.x, p.y, p.z));
      } else if (id1 === "agent0" || id2 === "agent0") {
        // Smooth monitoring curve from Agent 0 to the various databases
        const curve = new THREE.CatmullRomCurve3([
          new THREE.Vector3(p1.x, p1.y, p1.z),
          new THREE.Vector3(p1.x + (p2.x - p1.x) * 0.5, Math.max(p1.y, p2.y) + 2, (p1.z + p2.z) * 0.5),
          new THREE.Vector3(p2.x, p2.y, p2.z)
        ]);
        const pts = curve.getPoints(20);
        pts.forEach((p) => points.push(p.x, p.y, p.z));
      } else {
        // Angular 3D cyber-pipe connecting standard nodes (ZigZag connection)
        points.push(p1.x, p1.y, p1.z);
        points.push((p1.x + p2.x) / 2, p1.y, p1.z);
        points.push((p1.x + p2.x) / 2, p2.y, p2.z);
        points.push(p2.x, p2.y, p2.z);
      }

      const geometry = new LineGeometry();
      geometry.setPositions(points);

      const material = new LineMaterial({
        color: colors.line,
        linewidth: 4, // Make wires thicker
        resolution: new THREE.Vector2(window.innerWidth, window.innerHeight),
        transparent: true,
        opacity: 0.6,
      });

      const line = new Line2(geometry, material);
      line.computeLineDistances();
      scene.add(line);
      wires.push({ line, id1, id2, baseMaterial: material });
    }

    // Agent 1 Connections
    connectNodes("agent1", "db_resume");

    // Agent 2 Connections
    connectNodes("agent2", "db_resume");
    connectNodes("agent2", "db_candidate");

    // Agent 3 Connections
    connectNodes("agent3", "db_candidate");
    connectNodes("agent3", "db_responder");

    // Agent 4 Connections
    connectNodes("agent4", "db_responder");
    connectNodes("agent4", "db_selected");

    // All agents continuously log to Master.dB
    ["agent1", "agent2", "agent3", "agent4", "agent0"].forEach((agent) => {
      connectNodes(agent, "db_master");
    });

    // Agent 0 monitors all database queues organically
    ["db_resume", "db_candidate", "db_responder", "db_selected"].forEach((db) => {
      connectNodes("agent0", db);
    });

    // Label updating fn
    function updateLabels() {
      // Find canvas bounds 
      const rect = renderer.domElement.getBoundingClientRect();

      Object.values(nodes).forEach((node) => {
        const vec = node.mesh.position.clone();
        vec.project(camera);
        const x = (vec.x * 0.5 + 0.5) * rect.width;
        const y = (vec.y * -0.5 + 0.5) * rect.height;

        // Hide labels if they wrap behind the camera or out of bounds (useful when spinning around)
        if (vec.z > 1.0) {
          node.label.style.display = "none";
        } else {
          node.label.style.display = "block";
          node.label.style.left = `${x}px`;
          node.label.style.top = `${y + 35}px`;
        }
      });
    }

    // Glow interaction fn
    function triggerGlow(id: string) {
      const node = nodes[id];
      if (!node) return;

      const mat = node.material;
      const targetColor = node.outlineColor;

      new TWEEN.Tween(mat.emissive)
        .to(new THREE.Color(targetColor), 300)
        .easing(TWEEN.Easing.Quadratic.Out)
        .yoyo(true)
        .repeat(1)
        .onComplete(() => {
          mat.emissive.setHex(0x000000);
        })
        .start();

      node.label.style.color = "#fff";
      node.label.style.textShadow = `0 0 10px #${targetColor.toString(16)}, 0 0 20px #${targetColor.toString(16)}`;
      setTimeout(() => {
        node.label.style.color = "#ccc";
        node.label.style.textShadow = "0 0 5px #000";
      }, 600);

      wires.forEach((w) => {
        if (w.id1 === id || w.id2 === id) {
          w.baseMaterial.color.setHex(targetColor);
          w.baseMaterial.opacity = 1.0;
          setTimeout(() => {
            w.baseMaterial.color.setHex(colors.line);
            w.baseMaterial.opacity = 0.6;
          }, 600);
        }
      });
    }

    // Fetch interval
    const pollBackend = async () => {
      try {
        const res = await fetch(`${backendBaseUrl}/api/agent0/status`);
        if (res.ok) {
          const data: StatusData = await res.json();
          const lastData = statusRef.current;

          if (lastData) {
            if (data.master_db.total_logs !== lastData.master_db.total_logs) {
              triggerGlow("db_master");
              const agents = ["agent0", "agent1", "agent2", "agent3", "agent4"];
              triggerGlow(agents[Math.floor(Math.random() * agents.length)]);
            }
            if (data.resume_db.screened_resumes !== lastData.resume_db.screened_resumes) {
              triggerGlow("db_resume");
              triggerGlow("agent1");
              triggerGlow("agent2");
            }
            if (data.candidate_db.candidates_in_queue !== lastData.candidate_db.candidates_in_queue) {
              triggerGlow("db_candidate");
              triggerGlow("agent2");
              triggerGlow("agent3");
            }
            if (data.responder_db.total_responders !== lastData.responder_db.total_responders) {
              triggerGlow("db_responder");
              triggerGlow("agent3");
            }
            if (data.selected_db.selected_candidates !== lastData.selected_db.selected_candidates) {
              triggerGlow("db_selected");
              triggerGlow("agent4");
            }
          } else {
            // Initial blast
            Object.keys(nodes).forEach((k, i) => {
              setTimeout(() => triggerGlow(k), i * 150);
            });
          }
          statusRef.current = data;
        }
      } catch (e) {
        // Ignored
      }
    };

    const statusInterval = setInterval(pollBackend, 2000);

    // Initial load
    setTimeout(pollBackend, 500);

    // Render loop
    let animationFrameId: number;
    const animate = (time: number) => {
      animationFrameId = requestAnimationFrame(animate);
      TWEEN.update(time);
      controls.update(); // Used for damping and autoRotate

      Object.values(nodes).forEach((node) => {
        if (node.type === "db") {
          // Allow gentle up/down floating for databases, but kill rotation
          node.mesh.position.y = node.baseY + Math.sin((time + node.mesh.position.x * 100) / 1000) * 0.2;
        }
      });

      updateLabels();
      renderer.render(scene, camera);
    };
    animate(0);

    // Resize handling
    const handleResize = () => {
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);

      // Thicker line resolution update
      scene.traverse((child) => {
        if ((child as any).isLineSegments2 || (child as any).isLine2) {
          (child as any).material.resolution.set(window.innerWidth, window.innerHeight);
        }
      });
    };
    window.addEventListener("resize", handleResize);

    // Raycaster for Clicking Agents
    const raycaster = new THREE.Raycaster();
    const mouse = new THREE.Vector2();
    let isDragging = false;
    currentMount.addEventListener("mousedown", () => { isDragging = false; });
    currentMount.addEventListener("mousemove", () => { isDragging = true; });
    
    const onMouseClick = (event: MouseEvent) => {
      if (isDragging) return; // Ignore drag interactions
      
      const rect = currentMount.getBoundingClientRect();
      const clientX = event.clientX - rect.left;
      const clientY = event.clientY - rect.top;

      mouse.x = (clientX / currentMount.clientWidth) * 2 - 1;
      mouse.y = -(clientY / currentMount.clientHeight) * 2 + 1;
      raycaster.setFromCamera(mouse, camera);

      const interactableMeshes: THREE.Object3D[] = [];
      Object.entries(nodes).forEach(([id, node]) => {
        if (node.type === "agent" || node.type === "db") {
           const selectId = id;
           node.mesh.userData = { selectId, type: node.type }; 
           node.mesh.children.forEach(c => c.userData = { selectId, type: node.type });
           interactableMeshes.push(node.mesh);
        }
      });

      const intersects = raycaster.intersectObjects(interactableMeshes, true);
      
      if (intersects.length > 0) {
        let obj: any = intersects[0].object;
        while (obj && !obj.userData.selectId && obj.parent) {
          obj = obj.parent;
        }
        if (obj && obj.userData.selectId) {
          const uType = obj.userData.type;
          if (uType === "agent") {
            setSelectedAgent(obj.userData.selectId);
            setSelectedDb(null);
          } else if (uType === "db") {
            setSelectedDb(obj.userData.selectId);
            setSelectedAgent(null);
          }
        }
      } else {
        setSelectedAgent(null);
        setSelectedDb(null);
      }
    };
    currentMount.addEventListener("click", onMouseClick);

    // Cleanup Unmount Hook
    return () => {
      window.removeEventListener("resize", handleResize);
      currentMount.removeEventListener("click", onMouseClick);
      clearInterval(statusInterval);
      cancelAnimationFrame(animationFrameId);
      controls.dispose();
      renderer.dispose();
      if (currentMount.contains(renderer.domElement)) {
        currentMount.removeChild(renderer.domElement);
      }
      if (currentMount.contains(labelsContainer)) {
        currentMount.removeChild(labelsContainer);
      }
    };
  }, []);

  // Poll logs dynamically whenever an Agent is selected
  useEffect(() => {
    if (!selectedAgent) return;
    
    const fetchLogs = async () => {
      try {
        const res = await fetch(`${backendBaseUrl}/api/${selectedAgent}/logs?limit=40`);
        if (res.ok) {
          const data = await res.json();
          setAgentLogs(data.logs || []);
        }
      } catch (e) {
        // graceful fail if not available
      }
    };

    fetchLogs();
    const interval = setInterval(fetchLogs, 2500); // Polling logs every 2.5s
    return () => clearInterval(interval);
  }, [selectedAgent]);

  // Poll DB contents dynamically whenever a DB is selected
  useEffect(() => {
    if (!selectedDb) return;
    
    // map "db_master" -> "master", "db_resume" -> "resume"
    const dbName = selectedDb.replace("db_", "");
    
    const fetchDbData = async () => {
      try {
        const res = await fetch(`${backendBaseUrl}/api/db/${dbName}?limit=40`);
        if (res.ok) {
          const resData = await res.json();
          setDbData(resData.data || []);
        }
      } catch (e) { }
    };

    fetchDbData();
    const interval = setInterval(fetchDbData, 2500); 
    return () => clearInterval(interval);
  }, [selectedDb]);

  // Fetch initial automation status
  useEffect(() => {
    const fetchAutomationStatus = async () => {
      try {
        const res = await fetch(`${backendBaseUrl}/api/toggle_status`);
        if (res.ok) {
          const data = await res.json();
          setAutomationRunning(data.automation_running);
        }
      } catch (e) {}
    };
    fetchAutomationStatus();
    const interval = setInterval(fetchAutomationStatus, 5000);
    return () => clearInterval(interval);
  }, []);

  // Handlers
  const handleAgent0Submit = async () => {
    if (!agent0Input.trim() || isAgent0Typing) return;
    const newMsg = { role: "user", content: agent0Input };
    setAgent0ChatMsgs(prev => [...prev, newMsg]);
    setAgent0Input("");
    setIsAgent0Typing(true);
    
    try {
      const res = await fetch(`${backendBaseUrl}/api/agent0/chat`, {
        method: "POST",
        body: JSON.stringify({ history: agent0ChatMsgs, new_message: newMsg.content }),
        headers: { "Content-Type": "application/json" }
      });
      const data = await res.json();
      if (data.success) {
        setAgent0ChatMsgs(prev => [...prev, { role: "assistant", content: data.response }]);
      } else {
        setAgent0ChatMsgs(prev => [...prev, { role: "assistant", content: "Error: " + data.error }]);
      }
    } catch (err) {
      setAgent0ChatMsgs(prev => [...prev, { role: "assistant", content: "Network error connecting to Agent 0." }]);
    }
    setIsAgent0Typing(false);
  };

  const handleAgent1Submit = async () => {
    setIsSubmitting(true);
    try {
      await fetch(`${backendBaseUrl}/api/agent1/screen`, {
        method: "POST",
        body: JSON.stringify({ job_description: jobDescription, num_resumes: numResumes }),
        headers: { "Content-Type": "application/json" },
      });
      // The backend pipeline runs asynchronously. Status drops will appear via logs.
    } catch {}
    setIsSubmitting(false);
  };

  const handleAgent4Submit = async () => {
    setIsSubmitting(true);
    try {
      await fetch(`${backendBaseUrl}/api/agent4/config`, {
        method: "POST",
        body: JSON.stringify({ hr_system_prompt: hrPrompt }),
        headers: { "Content-Type": "application/json" },
      });
    } catch {}
    setIsSubmitting(false);
  };

  const handleToggleAutomation = async () => {
    const newState = !automationRunning;
    setAutomationRunning(newState); // Optimistic UI update
    try {
      await fetch(`${backendBaseUrl}/api/toggle`, {
        method: "POST",
        body: JSON.stringify({ running: newState }),
        headers: { "Content-Type": "application/json" },
      });
    } catch {}
  };

  return (
    <div className="relative w-full h-screen overflow-hidden bg-[#0b0c10]">
      {loading && (
        <div className="absolute inset-0 flex items-center justify-center text-cyan-400 font-mono tracking-widest text-sm z-50">
          INITIALIZING SECURE PIPELINE VISUALISATION...
        </div>
      )}
      <div ref={mountRef} className="absolute inset-0 w-full h-full cursor-move" />

      {/* UI Overlay for aesthetic modern feel */}
      <div className="absolute top-6 left-8 pointer-events-none z-20">
        <h1 className="text-3xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-teal-400 to-cyan-200 tracking-tight">
          System Overview
        </h1>
        <p className="text-cyan-600/60 font-mono text-xs mt-1 uppercase tracking-[0.2em] flex items-center gap-2">
          <span className={`w-2 h-2 rounded-full animate-pulse ${automationRunning ? 'bg-cyan-500' : 'bg-red-500'}`}></span>
          {automationRunning ? 'Live Pipeline Active' : 'Pipeline Paused'}
        </p>
      </div>

      {/* Manual Start / Stop Toggle */}
      <div className="absolute top-6 right-8 z-30 pointer-events-auto">
        <button
          onClick={handleToggleAutomation}
          className={`px-5 py-2 font-mono text-xs font-bold uppercase tracking-wider rounded border shadow-lg transition-all duration-300 flex items-center gap-3 ${
            automationRunning 
            ? 'bg-red-900/60 border-red-500/50 text-red-200 hover:bg-red-800/80 hover:border-red-400' 
            : 'bg-teal-900/60 border-teal-500/50 text-teal-200 hover:bg-teal-800/80 hover:border-teal-400'
          }`}
        >
          <div className={`w-2.5 h-2.5 rounded-full ${automationRunning ? 'bg-red-500 shadow-[0_0_8px_rgba(239,68,68,0.8)]' : 'bg-teal-500 shadow-[0_0_8px_rgba(20,184,166,0.8)]'}`}></div>
          {automationRunning ? 'Stop Automation' : 'Start Automation'}
        </button>
      </div>

      <div className="absolute bottom-6 right-8 text-right pointer-events-none z-20 font-mono text-xs text-slate-500">
        <p>ORBIT CONTROLS: ENABLED</p>
        <p>DRAG TO PAN • SCROLL TO ZOOM • CLICK TO SELECT</p>
      </div>

      {/* HR Agent Interaction Sidebar */}
      {selectedAgent && (
        <div className="absolute top-0 right-0 w-[400px] h-full bg-[#0b0c10]/95 backdrop-blur-md border-l border-cyan-500/30 shadow-2xl z-50 transform flex flex-col font-mono overflow-hidden transition-all duration-300">
          
          {/* Header */}
          <div className="p-5 border-b border-cyan-500/30 flex justify-between items-center bg-gradient-to-r from-cyan-900/40 to-transparent">
            <div>
              <h2 className="text-xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-cyan-300 to-blue-400 capitalize">
                {selectedAgent.replace("agent", "Agent ")}
              </h2>
              <p className="text-[10px] text-cyan-200/50 uppercase tracking-widest mt-1">
                Command & Control Interface
              </p>
            </div>
            <button 
              onClick={() => setSelectedAgent(null)}
              className="w-8 h-8 rounded-md bg-red-500/10 text-red-400 hover:bg-red-500/20 flex items-center justify-center transition"
            >
              ✕
            </button>
          </div>

          {/* Config Controls (If needed) */}
          <div className="p-5 flex-shrink-0">
            {selectedAgent === "agent1" && (
              <div className="space-y-4">
                <h3 className="text-xs uppercase text-cyan-500 tracking-wider mb-2 border-b border-cyan-800 pb-2">HR Configuration</h3>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Job Description Requirements</label>
                  <textarea 
                    className="w-full bg-[#121212] border border-cyan-500/30 rounded p-2 text-sm text-cyan-100 placeholder-slate-600 focus:outline-none focus:border-cyan-400 h-24 resize-none"
                    placeholder="E.g. We need a NextJS Developer with 5 YOE..."
                    value={jobDescription}
                    onChange={(e) => setJobDescription(e.target.value)}
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Total Resumes to Filter</label>
                  <input 
                    type="number" 
                    className="w-full bg-[#121212] border border-cyan-500/30 rounded p-2 text-sm text-cyan-100 focus:outline-none focus:border-cyan-400"
                    value={numResumes}
                    onChange={(e) => setNumResumes(Number(e.target.value))}
                  />
                </div>
                <button 
                  onClick={handleAgent1Submit}
                  disabled={isSubmitting}
                  className="w-full bg-cyan-600 hover:bg-cyan-500 text-white font-bold py-2 px-4 rounded transition disabled:opacity-50"
                >
                  {isSubmitting ? "INITIATING..." : "START AUTOMATION"}
                </button>
              </div>
            )}

            {selectedAgent === "agent4" && (
              <div className="space-y-4">
                <h3 className="text-xs uppercase text-cyan-500 tracking-wider mb-2 border-b border-cyan-800 pb-2">Interview Configuration</h3>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">HR Agent System Prompt</label>
                  <textarea 
                    className="w-full bg-[#121212] border border-cyan-500/30 rounded p-2 text-sm text-cyan-100 placeholder-slate-600 focus:outline-none focus:border-cyan-400 h-32 resize-none"
                    placeholder="Strict guidelines for AI interviewer to follow..."
                    value={hrPrompt}
                    onChange={(e) => setHrPrompt(e.target.value)}
                  />
                </div>
                <button 
                  onClick={handleAgent4Submit}
                  disabled={isSubmitting}
                  className="w-full bg-cyan-600 hover:bg-cyan-500 text-white font-bold py-2 px-4 rounded transition disabled:opacity-50"
                >
                  {isSubmitting ? "SAVING..." : "UPDATE POLICIES"}
                </button>
              </div>
            )}
            
            {selectedAgent === "agent0" && (
              <div className="space-y-4 flex flex-col h-[300px]">
                <h3 className="text-xs uppercase text-cyan-500 tracking-wider mb-2 border-b border-cyan-800 pb-2">HR Chat Assistant</h3>
                <div className="flex-1 overflow-y-auto space-y-3 pr-2 custom-scrollbar text-xs">
                  {agent0ChatMsgs.map((msg, idx) => (
                    <div key={idx} className={`p-2 rounded ${msg.role === 'user' ? 'bg-cyan-900/40 border border-cyan-700/50 text-cyan-100 ml-4' : 'bg-[#121212]/80 border-l-2 border-cyan-500 text-slate-300 mr-4 whitespace-pre-wrap'}`}>
                      <div className="font-bold text-[9px] uppercase tracking-widest opacity-50 mb-1">{msg.role === 'user' ? 'HR' : 'Agent 0'}</div>
                      <span dangerouslySetInnerHTML={{ __html: msg.content.replace(/\ng/g, '<br/>') }} />
                    </div>
                  ))}
                  {isAgent0Typing && (
                     <div className="bg-[#121212]/80 border-l-2 border-cyan-500 text-slate-300 mr-4 p-2 rounded animate-pulse text-xs">Thinking...</div>
                  )}
                </div>
                <div className="flex gap-2">
                  <input 
                    type="text" 
                    className="flex-1 bg-[#121212] border border-cyan-500/30 rounded p-2 text-xs text-cyan-100 placeholder-slate-600 focus:outline-none focus:border-cyan-400"
                    placeholder="Ask about the pipeline..."
                    value={agent0Input}
                    onChange={(e) => setAgent0Input(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && handleAgent0Submit()}
                  />
                  <button 
                    onClick={handleAgent0Submit}
                    disabled={isAgent0Typing}
                    className="bg-cyan-600 hover:bg-cyan-500 text-white font-bold py-2 px-3 rounded transition disabled:opacity-50 text-xs"
                  >
                    SEND
                  </button>
                </div>
              </div>
            )}
            
            {selectedAgent !== "agent0" && selectedAgent !== "agent1" && selectedAgent !== "agent4" && (
              <div className="p-3 text-xs bg-cyan-900/20 border border-cyan-800 rounded text-cyan-300/60 leading-relaxed">
                This agent operates autonomously as part of the background pipeline. It requires no manual parameters from HR.
              </div>
            )}
          </div>

          {/* Live Action Logs Terminal */}
          <div className="flex-1 overflow-hidden flex flex-col p-5 bg-black/40 border-t border-cyan-500/20">
            <h3 className="text-xs uppercase text-cyan-500 tracking-wider mb-3 flex items-center justify-between">
              <span>Live Action Logs</span>
              <span className="w-2 h-2 rounded-full bg-red-500 animate-pulse" title="Recording"></span>
            </h3>
            <div className="flex-1 overflow-y-auto pr-2 space-y-3 custom-scrollbar">
              {agentLogs.length === 0 ? (
                <div className="text-xs text-slate-500 italic">Listening for incoming payload logs...</div>
              ) : (
                agentLogs.map((log: any, idx) => (
                  <div key={idx} className={`bg-[#121212]/80 border-l-2 p-2 rounded-r text-[10px] sm:text-xs shadow-md ${log.status === 'FAILED' ? 'border-red-500 text-red-100' : 'border-cyan-500 text-cyan-100'}`}>
                    <div className="flex justify-between items-center mb-1">
                      <span className="font-bold uppercase tracking-wider text-[9px] text-cyan-400">{log.action || "Log"}</span>
                      {log.timestamp && <span className="text-[8px] text-slate-500">{new Date(log.timestamp).toLocaleTimeString()}</span>}
                    </div>
                    {log.status && <div className="text-[8px] mb-1 font-semibold opacity-70">[{log.status}]</div>}
                    <div className="text-slate-300 w-full break-words whitespace-pre-wrap">{log.details || String(log)}</div>
                  </div>
                ))
              )}
            </div>
          </div>
          
        </div>
      )}

      {/* Database Viewer Sidebar */}
      {selectedDb && (
        <div className="absolute top-0 right-0 w-[450px] h-full bg-[#0b0c10]/95 backdrop-blur-md border-l border-red-500/30 shadow-2xl z-50 transform flex flex-col font-mono overflow-hidden transition-all duration-300">
          
          <div className="p-5 border-b border-red-500/30 flex justify-between items-center bg-gradient-to-r from-red-900/40 to-transparent">
            <div>
              <h2 className="text-xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-red-300 to-orange-400 capitalize">
                {selectedDb.replace("db_", "")}.dB
              </h2>
              <p className="text-[10px] text-red-200/50 uppercase tracking-widest mt-1">
                Live Data Repository Viewer
              </p>
            </div>
            <button 
              onClick={() => setSelectedDb(null)}
              className="w-8 h-8 rounded-md bg-red-500/10 text-red-400 hover:bg-red-500/20 flex items-center justify-center transition"
            >
              ✕
            </button>
          </div>

          <div className="flex-1 overflow-hidden flex flex-col p-5 bg-black/40">
            <h3 className="text-xs uppercase text-red-500 tracking-wider mb-3">Database Records</h3>
            <div className="flex-1 overflow-y-auto pr-2 space-y-3 custom-scrollbar">
              {dbData.length === 0 ? (
                <div className="text-xs text-slate-500 italic">No records found...</div>
              ) : (
                dbData.map((row, idx) => (
                  <div key={idx} className="bg-[#121212]/80 border-l-2 border-red-500 p-3 rounded-r text-[10px] sm:text-xs text-slate-300 shadow-md">
                    {/* Pretty Print JSON keys dynamically */}
                    {Object.entries(row).map(([key, value]) => {
                      if (key === "timestamp") return <div key={key} className="text-[9px] text-red-400/80 mb-1">{String(value)}</div>;
                      if (!value) return null;
                      return (
                        <div key={key} className="mb-1">
                          <span className="text-red-300/60 uppercase">{key}: </span>
                          <span className="text-cyan-100">{String(value).substring(0, 150)}{String(value).length > 150 ? "..." : ""}</span>
                        </div>
                      )
                    })}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

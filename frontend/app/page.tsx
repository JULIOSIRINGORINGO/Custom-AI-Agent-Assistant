"use client";

import { useState, useEffect } from "react";
import Header from "../components/Header";
import Sidebar from "../components/Sidebar";
import Chatbox from "../components/Chatbox";
import CanvasDrawer from "../components/CanvasDrawer";
import AIInsights from "../components/AIInsights";

type Session = {
  id: number;
  title: string;
  total_qty: number;
  created_at: string;
  updated_at: string;
};

type Message = {
  sender: 'admin' | 'assistant';
  content: string;
  suggestedBrands?: any[];
  suggestions?: string[];
  mlConfidence?: { overall: number; level: string } | null;
};

export default function Home() {
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isCanvasOpen, setIsCanvasOpen] = useState(false);
  const [isInsightsOpen, setIsInsightsOpen] = useState(false);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [outputData, setOutputData] = useState<any>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  const toggleSidebar = () => {
    setIsSidebarCollapsed(!isSidebarCollapsed);
  };

  const closeCanvas = () => {
    setIsCanvasOpen(false);
  };

  // Fetch initial history
  useEffect(() => {
    fetch("http://localhost:8000/api/sessions")
      .then((res) => res.json())
      .then((data) => {
        if (Array.isArray(data)) {
          setSessions(data);
        } else if (data && data.sessions) {
          setSessions(data.sessions);
        }
      })
      .catch((err) => console.error("Error fetching sessions:", err));
  }, []);

  const fetchSession = async (id: number) => {
    try {
      const res = await fetch(`http://localhost:8000/api/sessions/${id}`);
      const data = await res.json();
      if (data) {
        if (data.messages) {
          const fetchedMessages = data.messages.map((m: any, idx: number) => {
            const isLastAssistant = m.sender === 'assistant' && idx === data.messages.length - 1;
            return {
              sender: m.sender as 'admin' | 'assistant',
              content: m.message,
              suggestedBrands: (isLastAssistant && data.canvas_output?.requires_confirmation)
                ? data.canvas_output.suggested_brands
                : undefined,
              mlConfidence: (isLastAssistant && data.canvas_output?.ml_confidence)
                ? { overall: data.canvas_output.ml_confidence, level: getConfidenceLevel(data.canvas_output.ml_confidence) }
                : null
            };
          });
          setMessages(fetchedMessages);
        }
        
        if (data.canvas_output) {
          setOutputData({
            brand: data.canvas_output.brand,
            brand_source: data.canvas_output.brand_source,
            color: data.canvas_output.color,
            sizes: data.canvas_output.sizes || [],
            plain_text: data.canvas_output.clean_output,
            requires_confirmation: data.canvas_output.requires_confirmation,
            raw_text: data.canvas_output.raw_text,
            ml_confidence: data.canvas_output.ml_confidence 
              ? { overall: data.canvas_output.ml_confidence, level: getConfidenceLevel(data.canvas_output.ml_confidence), parser: 0.8, classifier: 0.7, brand: 0.9, accuracy_factor: 0.85 }
              : null,
          });
          setIsCanvasOpen(true);
        } else {
          setOutputData(null);
          setIsCanvasOpen(false);
        }
      }
    } catch (err) {
      console.error("Error fetching session details:", err);
    }
  };

  const getConfidenceLevel = (score: number): string => {
    if (score >= 0.85) return 'high';
    if (score >= 0.65) return 'medium';
    return 'low';
  };

  const handleSelectSession = (id: number) => {
    setActiveSessionId(id);
    setIsInsightsOpen(false);
    fetchSession(id);
  };

  const handleNewSession = () => {
    setActiveSessionId(null);
    setMessages([]);
    setOutputData(null);
    setIsCanvasOpen(false);
    setIsInsightsOpen(false);
  };

  const handleSubmitOrder = async (text: string) => {
    const newMsg: Message = { sender: "admin", content: text };
    setMessages((prev) => [...prev, newMsg]);
    setIsLoading(true);

    try {
      const payload = {
        session_id: activeSessionId,
        raw_text: text,
      };

      const res = await fetch("http://localhost:8000/api/parse-order", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Server error: ${res.status}`);
      }

      const data = await res.json();
      if (data.session_id && !activeSessionId) {
        setActiveSessionId(data.session_id);
        // Refresh sessions list
        const sRes = await fetch("http://localhost:8000/api/sessions");
        const sData = await sRes.json();
        setSessions(Array.isArray(sData) ? sData : (sData.sessions || []));
      }

      setOutputData({
        ...data,
        raw_text: text,
      });
      
      if (!data.is_conversational) {
        setIsCanvasOpen(true);
      }

      const botMsg: Message = { 
        sender: "assistant", 
        content: data.assistant_message || `Pesanan berhasil diproses.`,
        suggestedBrands: data.suggested_brands,
        suggestions: data.suggestions || [],
        mlConfidence: data.ml_confidence ? { overall: data.ml_confidence.overall, level: data.ml_confidence.level } : null
      };
      setMessages((prev) => [...prev, botMsg]);

    } catch (err: any) {
      console.error("Submit order error:", err);
      setMessages((prev) => [
        ...prev,
        { sender: "assistant" as const, content: `⚠️ Terjadi kesalahan saat memproses pesanan: ${err.message}` },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSaveCorrection = async (correction: {
    brand: string;
    color: string;
    sizes: { size: string; qty: number }[];
    clean_output: string;
  }) => {
    if (!activeSessionId || !outputData) return;

    try {
      const payload = {
        session_id: activeSessionId,
        raw_text: outputData.raw_text || "",
        previous_brand: outputData.brand || null,
        corrected_brand: correction.brand,
        previous_color: outputData.color || null,
        corrected_color: correction.color,
        previous_output: outputData.plain_text || null,
        corrected_output: correction.clean_output,
        sizes: correction.sizes,
      };

      const res = await fetch("http://localhost:8000/api/save-correction", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        throw new Error(`Failed to save correction: ${res.status}`);
      }

      const result = await res.json();

      // Refresh session details
      await fetchSession(activeSessionId);

      // Refresh history list
      const histRes = await fetch("http://localhost:8000/api/sessions");
      const histData = await histRes.json();
      setSessions(Array.isArray(histData) ? histData : (histData.sessions || []));

    } catch (err) {
      console.error("Error saving correction:", err);
    }
  };

  const handleSelectSuggestedBrand = async (brandName: string) => {
    if (!activeSessionId || !outputData) return;

    const formatPlainText = (brandVal: string, colorVal: string, sizesList: { size: string; qty: number }[]) => {
      const parts = [brandVal, colorVal];
      sizesList.forEach(s => {
        parts.push(`${s.size} ${s.qty}`);
      });
      const total = sizesList.reduce((acc, curr) => acc + curr.qty, 0);
      return `${parts.join('\n')}\nTOTAL ${total} PCS`;
    };

    const newOutput = formatPlainText(brandName, outputData.color || "BLACK", outputData.sizes || []);

    await handleSaveCorrection({
      brand: brandName,
      color: outputData.color || "BLACK",
      sizes: outputData.sizes || [],
      clean_output: newOutput
    });
  };

  return (
    <div className="app-container" style={{ flexDirection: 'row' }}>
      <Sidebar
        isCollapsed={isSidebarCollapsed}
        sessions={sessions}
        activeSessionId={activeSessionId}
        onSelectSession={handleSelectSession}
        onNewSession={handleNewSession}
        toggleSidebar={toggleSidebar}
        onOpenInsights={() => setIsInsightsOpen(true)}
        isLoggedIn={isLoggedIn}
        onLogin={() => setIsLoggedIn(true)}
      />

      <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minWidth: 0 }}>
        <Header 
          toggleSidebar={toggleSidebar} 
          isCollapsed={isSidebarCollapsed} 
          isLoggedIn={isLoggedIn}
          onLogin={() => setIsLoggedIn(true)}
          onLogout={() => setIsLoggedIn(false)}
        />

        <div className="main-layout" style={{ height: 'calc(100vh - 56px)', width: '100%' }}>
          {isInsightsOpen ? (
            <AIInsights isOpen={isInsightsOpen} onClose={() => setIsInsightsOpen(false)} />
          ) : (
            <>
              <Chatbox
                messages={messages}
                onSubmitOrder={handleSubmitOrder}
                isLoading={isLoading}
                onSelectSuggestedBrand={handleSelectSuggestedBrand}
              />

              <CanvasDrawer
                isOpen={isCanvasOpen}
                onClose={closeCanvas}
                outputData={outputData}
                onSaveCorrection={handleSaveCorrection}
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
}

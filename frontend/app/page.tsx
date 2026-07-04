"use client";

import { useState, useEffect, useRef } from "react";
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
  image?: string;
  suggestedBrands?: any[];
  suggestions?: string[];
  mlConfidence?: { overall: number; level: string } | null;
  created_at?: string;
  isStreaming?: boolean;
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
  const [authToken, setAuthToken] = useState<string | null>(null);
  const [userProfile, setUserProfile] = useState<any>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  const handleCancelStream = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      setIsLoading(false);
      setMessages((prev) => {
        if (prev.length === 0) return prev;
        const last = prev[prev.length - 1];
        if (last.sender === 'assistant') {
          return [...prev.slice(0, -1), { ...last, isStreaming: false }];
        }
        return prev;
      });
    }
  };

  const toggleSidebar = () => {
    setIsSidebarCollapsed(!isSidebarCollapsed);
  };

  const closeCanvas = () => {
    setIsCanvasOpen(false);
  };

  const handleLogout = () => {
    localStorage.removeItem("arunika_auth_token");
    localStorage.removeItem("arunika_user_profile");
    setAuthToken(null);
    setUserProfile(null);
    setIsLoggedIn(false);
    setSessions([]);
    setMessages([]);
    setActiveSessionId(null);
    setOutputData(null);
    setIsCanvasOpen(false);
    setIsInsightsOpen(false);
  };

  const handleGoogleLoginCallback = async (response: any) => {
    try {
      const res = await fetch("http://localhost:8000/api/auth/google", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ credential: response.credential }),
      });
      if (!res.ok) throw new Error("Gagal login dengan Google");
      const data = await res.json();
      
      localStorage.setItem("arunika_auth_token", data.token);
      localStorage.setItem("arunika_user_profile", JSON.stringify(data.user));
      
      setAuthToken(data.token);
      setUserProfile(data.user);
      setIsLoggedIn(true);
    } catch (err) {
      console.error("Login callback error:", err);
    }
  };

  // Initial localStorage check
  useEffect(() => {
    const savedToken = localStorage.getItem("arunika_auth_token");
    const savedProfile = localStorage.getItem("arunika_user_profile");
    if (savedToken && savedProfile) {
      setAuthToken(savedToken);
      setUserProfile(JSON.parse(savedProfile));
      setIsLoggedIn(true);
    }
  }, []);

  // Google identity services init
  useEffect(() => {
    if (!isLoggedIn && typeof window !== "undefined") {
      const initGoogle = () => {
        if ((window as any).google) {
          (window as any).google.accounts.id.initialize({
            client_id: "493277419506-bvuq0hracr12pt28oclnh6262j9mriqv.apps.googleusercontent.com",
            callback: handleGoogleLoginCallback,
          });
          const btnElem = document.getElementById("google-signin-btn");
          if (btnElem) {
            (window as any).google.accounts.id.renderButton(
              btnElem,
              { theme: "outline", size: "large", width: 200 }
            );
          }
        }
      };
      
      if ((window as any).google) {
        initGoogle();
      } else {
        const interval = setInterval(() => {
          if ((window as any).google) {
            initGoogle();
            clearInterval(interval);
          }
        }, 500);
        return () => clearInterval(interval);
      }
    }
  }, [isLoggedIn]);

  // Fetch initial history
  useEffect(() => {
    if (!authToken) {
      setSessions([]);
      return;
    }
    fetch("http://localhost:8000/api/sessions", {
      headers: { "Authorization": `Bearer ${authToken}` }
    })
      .then((res) => {
        if (res.status === 401) {
          handleLogout();
          throw new Error("Session expired");
        }
        return res.json();
      })
      .then((data) => {
        if (Array.isArray(data)) {
          setSessions(data);
        } else if (data && data.sessions) {
          setSessions(data.sessions);
        }
      })
      .catch((err) => console.error("Error fetching sessions:", err));
  }, [authToken]);

  const fetchSession = async (id: number) => {
    if (!authToken) return;
    try {
      const res = await fetch(`http://localhost:8000/api/sessions/${id}`, {
        headers: { "Authorization": `Bearer ${authToken}` }
      });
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

  const handleSubmitOrder = async (text: string, image?: string) => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }

    const newMsg: Message = { 
      sender: "admin", 
      content: text, 
      image,
      created_at: new Date().toISOString()
    };
    setMessages((prev) => [...prev, newMsg]);
    setIsLoading(true);

    const controller = new AbortController();
    abortControllerRef.current = controller;

    // Append streaming message placeholder
    const botMsgPlaceholder: Message = {
      sender: "assistant",
      content: "",
      created_at: new Date().toISOString(),
      isStreaming: true
    };
    setMessages((prev) => [...prev, botMsgPlaceholder]);

    try {
      const payload: any = {
        session_id: activeSessionId,
        raw_text: text,
      };
      
      if (image) {
        payload.image_data = image;
      }

      const response = await fetch("http://localhost:8000/api/chat-stream", {
        method: "POST",
        headers: { 
          "Content-Type": "application/json",
          "Authorization": authToken ? `Bearer ${authToken}` : ""
        },
        body: JSON.stringify(payload),
        signal: controller.signal
      });

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.detail || `Server error: ${response.status}`);
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();
      if (!reader) throw new Error("Gagal menginisialisasi stream reader.");

      let done = false;
      let textBuffer = "";
      let accumulatedContent = "";
      let finalSuggestions: string[] = [];
      let finalCanvas: any = null;
      let newSessionId: number | null = null;

      while (!done) {
        const { value, done: doneReading } = await reader.read();
        done = doneReading;
        if (value) {
          const chunk = decoder.decode(value, { stream: !done });
          textBuffer += chunk;
          
          const lines = textBuffer.split("\n");
          textBuffer = lines.pop() || "";
          
          for (const line of lines) {
            const cleanLine = line.trim();
            if (cleanLine.startsWith("data: ")) {
              const jsonStr = cleanLine.slice(6).trim();
              if (jsonStr) {
                try {
                  const parsed = JSON.parse(jsonStr);
                  
                  if (parsed.token) {
                    accumulatedContent += parsed.token;
                    setMessages((prev) => {
                      if (prev.length === 0) return prev;
                      const last = prev[prev.length - 1];
                      if (last.sender === 'assistant') {
                        return [...prev.slice(0, -1), { ...last, content: accumulatedContent }];
                      }
                      return prev;
                    });
                  }
                  
                  if (parsed.cleaned_text !== undefined) {
                    accumulatedContent = parsed.cleaned_text;
                    setMessages((prev) => {
                      if (prev.length === 0) return prev;
                      const last = prev[prev.length - 1];
                      if (last.sender === 'assistant') {
                        return [...prev.slice(0, -1), { ...last, content: accumulatedContent }];
                      }
                      return prev;
                    });
                  }
                  
                  if (parsed.canvas) {
                    finalCanvas = parsed.canvas;
                  }
                  
                  if (parsed.suggestions) {
                    finalSuggestions = parsed.suggestions;
                  }
                  
                  if (parsed.session_id) {
                    newSessionId = parsed.session_id;
                  }
                } catch (e) {
                  console.error("Gagal parse SSE chunk:", e, jsonStr);
                }
              }
            }
          }
        }
      }

      setMessages((prev) => {
        if (prev.length === 0) return prev;
        const last = prev[prev.length - 1];
        if (last.sender === 'assistant') {
          return [
            ...prev.slice(0, -1), 
            { 
              ...last, 
              content: accumulatedContent || last.content, 
              isStreaming: false,
              suggestions: finalSuggestions,
              suggestedBrands: finalCanvas?.requires_confirmation ? finalCanvas.suggested_brands : undefined,
              mlConfidence: finalCanvas?.ml_confidence 
                ? { overall: finalCanvas.ml_confidence.overall, level: getConfidenceLevel(finalCanvas.ml_confidence.overall) } 
                : null
            }
          ];
        }
        return prev;
      });

      if (newSessionId && newSessionId !== activeSessionId) {
        setActiveSessionId(newSessionId);
        if (authToken) {
          const sRes = await fetch("http://localhost:8000/api/sessions", {
            headers: { "Authorization": `Bearer ${authToken}` }
          });
          const sData = await sRes.json();
          setSessions(Array.isArray(sData) ? sData : (sData.sessions || []));
        }
      }

      if (finalCanvas) {
        setOutputData({
          brand: finalCanvas.brand,
          brand_source: finalCanvas.brand_source,
          color: finalCanvas.color,
          sizes: finalCanvas.sizes || [],
          plain_text: finalCanvas.clean_output,
          requires_confirmation: finalCanvas.requires_confirmation,
          raw_text: text,
          ml_confidence: finalCanvas.ml_confidence 
            ? { 
                overall: finalCanvas.ml_confidence.overall, 
                level: getConfidenceLevel(finalCanvas.ml_confidence.overall), 
                parser: finalCanvas.ml_confidence.parser || 0.8, 
                classifier: finalCanvas.ml_confidence.classifier || 0.7, 
                brand: finalCanvas.ml_confidence.brand || 0.9, 
                accuracy_factor: finalCanvas.ml_confidence.accuracy_factor || 0.85 
              }
            : null,
        });
        setIsCanvasOpen(true);
      }

    } catch (err: any) {
      if (err.name === 'AbortError') {
        console.log("Stream aborted by user.");
      } else {
        console.error("Submit order error:", err);
        let friendlyMessage = err.message || "Terjadi kesalahan tidak diketahui.";
        if (
          friendlyMessage.includes("429") || 
          friendlyMessage.includes("RESOURCE_EXHAUSTED") || 
          friendlyMessage.includes("quota")
        ) {
          friendlyMessage = "Batas kuota gratis penggunaan AI (Gemini) telah habis. Silakan tunggu 1-2 menit atau hubungi administrator untuk beralih ke paket berbayar.";
        }
        
        setMessages((prev) => {
          const last = prev[prev.length - 1];
          if (last && last.sender === 'assistant' && last.isStreaming) {
            return [...prev.slice(0, -1), { sender: "assistant", content: `⚠️ ${friendlyMessage}`, isStreaming: false }];
          }
          return [...prev, { sender: "assistant", content: `⚠️ ${friendlyMessage}` }];
        });
      }
    } finally {
      setIsLoading(false);
      abortControllerRef.current = null;
    }
  };

  const handleSelectSuggestedBrand = (brandName: string) => {
    handleSubmitOrder(`Merek yang benar adalah ${brandName}`);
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
        userProfile={userProfile}
        onLogout={handleLogout}
      />

      <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minWidth: 0 }}>
        <Header 
          toggleSidebar={toggleSidebar} 
          isCollapsed={isSidebarCollapsed} 
          onToggleCanvas={() => setIsCanvasOpen(!isCanvasOpen)}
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
                onCancel={handleCancelStream}
              />

              <CanvasDrawer
                isOpen={isCanvasOpen}
                onClose={closeCanvas}
                outputData={outputData}
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
}

import { FormEvent, useEffect, useRef, useState } from "react";
import type {
  ChatMessage,
  ChatResponse,
  Product,
  Stock,
  ToolResult,
} from "./types";

function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [backendStatus, setBackendStatus] = useState<"checking" | "online" | "offline">("checking");
  const conversationEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    conversationEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  useEffect(() => {
    fetch("/api/health")
      .then((response) => {
        if (!response.ok) throw new Error("Backend unavailable");
        return response.json();
      })
      .then(() => setBackendStatus("online"))
      .catch(() => setBackendStatus("offline"));
  }, []);

  async function sendMessage(event?: FormEvent) {
    event?.preventDefault();
    const message = draft.trim();
    if (!message || isLoading) return;

    setMessages((current) => [
      ...current,
      { id: crypto.randomUUID(), role: "user", content: message },
    ]);
    setDraft("");
    setError(null);
    setIsLoading(true);

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, conversation_id: conversationId }),
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.detail ?? "The assistant could not process that request.");
      }

      const result = payload as ChatResponse;
      setConversationId(result.conversation_id);
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: result.response,
          result: result.tool_result,
          toolName: result.tool_name,
        },
      ]);
    } catch (requestError) {
      const messageText = requestError instanceof Error ? requestError.message : "Request failed.";
      setError(messageText);
      setMessages((current) => [
        ...current,
        { id: crypto.randomUUID(), role: "error", content: messageText },
      ]);
    } finally {
      setIsLoading(false);
    }
  }

  function resetConversation() {
    setConversationId(null);
    setMessages([]);
    setError(null);
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-lockup">
          <div className="brand-mark">AI</div>
          <div>
            <span className="eyebrow">Workspace</span>
            <h1>AI Inventory</h1>
          </div>
        </div>

        <div className="sidebar-card">
          <span className="sidebar-card-label">Assistant</span>
          <strong>Inventory intelligence</strong>
          <p>Search products, understand stock health, and update inventory in natural language.</p>
        </div>

        <div className="sidebar-bottom">
          <div className="connection-state">
            <span className={`status-dot ${backendStatus}`} />
            <span>
              {backendStatus === "online" && "Backend connected"}
              {backendStatus === "checking" && "Checking backend"}
              {backendStatus === "offline" && "Backend unavailable"}
            </span>
          </div>
          <button className="text-button" type="button" onClick={resetConversation}>
            New conversation
          </button>
        </div>
      </aside>

      <main className="chat-panel">
        <header className="chat-header">
          <div>
            <span className="eyebrow">AI Inventory Assistant</span>
            <h2>How can I help with your inventory?</h2>
          </div>
          <div className="header-badge">
            <span className="pulse-dot" />
            MCP connected
          </div>
        </header>

        <section className="conversation" aria-live="polite">
          <div className="conversation-inner">
            {messages.map((message) => (
              <MessageBubble key={message.id} message={message} />
            ))}
            {messages.length === 0 && (
              <div className="empty-state">
                <div className="empty-state-icon">⌁</div>
                <h3>Inventory intelligence, on demand.</h3>
                <p>Search products, check stock levels, or ask the assistant to update inventory.</p>
              </div>
            )}
            {isLoading && (
              <div className="message-row assistant-row">
                <div className="avatar assistant-avatar">AI</div>
                <div className="message-bubble assistant-bubble loading-bubble">
                  <span className="typing-dot" />
                  <span className="typing-dot" />
                  <span className="typing-dot" />
                </div>
              </div>
            )}
            <div ref={conversationEndRef} />
          </div>
        </section>

        <div className="composer-wrap">
          {error && <div className="error-banner">{error}</div>}
          <form className="composer" onSubmit={sendMessage}>
            <textarea
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  void sendMessage();
                }
              }}
              placeholder="Ask about stock, products, or SKUs..."
              rows={1}
              aria-label="Message the inventory assistant"
              disabled={isLoading}
            />
            <button className="send-button" type="submit" disabled={!draft.trim() || isLoading} aria-label="Send message">
              <span>Send</span>
              <span className="send-arrow">↗</span>
            </button>
          </form>
          <p className="composer-note">AI Inventory Assistant can update records through your connected MCP tools.</p>
        </div>
      </main>
    </div>
  );
}

function MessageBubble({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    return (
      <div className="message-row user-row">
        <div className="message-bubble user-bubble">{message.content}</div>
        <div className="avatar user-avatar">You</div>
      </div>
    );
  }

  return (
    <div className="message-row assistant-row">
      <div className="avatar assistant-avatar">AI</div>
      <div className={`message-bubble assistant-bubble ${message.role === "error" ? "error-bubble" : ""}`}>
        {!message.result?.structuredContent && <p>{message.content}</p>}
        {message.result && <StructuredResult result={message.result} toolName={message.toolName} />}
      </div>
    </div>
  );
}

function StructuredResult({ result, toolName }: { result: ToolResult; toolName?: string | null }) {
  const content = result.structuredContent;
  if (!content) return null;
  const products = content.products ?? [];
  const stock = content.stock;
  const product = content.product;

  return (
    <div className="result-card">
      <div className="result-header">
        <span className="result-label">{toolName?.replaceAll("_", " ") ?? "Inventory result"}</span>
        {content.success !== false && <span className="success-chip">Complete</span>}
      </div>
      {products.length > 0 && <ProductList products={products} />}
      {products.length === 0 && stock && <StockCard stock={stock} />}
      {products.length === 0 && !stock && product && <CreatedProductCard product={product} />}
      {products.length === 0 && !stock && !product && content.message && (
        <p className="result-empty">{content.message}</p>
      )}
    </div>
  );
}

function ProductList({ products }: { products: Product[] }) {
  return (
    <div className="product-list">
      {products.map((product) => (
        <div className="product-row" key={product.variant_id}>
          <div className="product-info">
            <strong>{product.product_name}</strong>
            <span>{product.variant_name} · {product.sku}</span>
          </div>
          <div className="product-stock">
            <span className={`stock-chip ${product.stock_status}`}>{formatStatus(product.stock_status)}</span>
            <strong>{product.quantity}</strong>
            <span className="stock-caption">units</span>
          </div>
        </div>
      ))}
    </div>
  );
}

function StockCard({ stock }: { stock: Stock }) {
  return (
    <div className="stock-card">
      <div>
        <span className="stock-caption">{stock.sku}</span>
        <strong>{stock.product_name}</strong>
        <span>{stock.variant_name}</span>
      </div>
      <div className="stock-number">
        <strong>{stock.quantity}</strong>
        <span>of {stock.reorder_level} reorder level</span>
        <span className={`stock-chip ${stock.stock_status}`}>{formatStatus(stock.stock_status)}</span>
      </div>
    </div>
  );
}

function CreatedProductCard({ product }: { product: NonNullable<ToolResult["structuredContent"]>["product"] }) {
  if (!product) return null;
  return (
    <div className="created-card">
      <strong>{product.product_name}</strong>
      <span>{product.category_name} · {product.sku}</span>
      <div className="created-meta">
        <span>{product.quantity} units</span>
        <span>Reorder at {product.reorder_level}</span>
      </div>
    </div>
  );
}

function formatStatus(status: string) {
  return status.replaceAll("_", " ");
}

export default App;

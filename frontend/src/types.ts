export type StockStatus = "available" | "low_stock" | "out_of_stock";

export type Product = {
  product_id: number;
  product_name: string;
  category_name: string;
  description: string | null;
  variant_id: number;
  sku: string;
  variant_name: string;
  price: number;
  quantity: number;
  reorder_level: number;
  stock_status: StockStatus;
};

export type Stock = {
  sku: string;
  product_name: string;
  variant_name: string;
  quantity: number;
  reorder_level: number;
  stock_status: StockStatus;
};

export type CreatedProduct = {
  product_id: number;
  variant_id: number;
  sku: string;
  product_name: string;
  category_name: string;
  quantity: number;
  reorder_level: number;
};

export type StructuredContent = {
  success?: boolean;
  message?: string;
  products?: Product[];
  stock?: Stock;
  product?: CreatedProduct;
};

export type ToolResult = {
  structuredContent?: StructuredContent;
  content?: Array<{ type?: string; text?: string }>;
  isError?: boolean;
};

export type ToolExecution = {
  tool_name: string;
  arguments: Record<string, unknown>;
  status: "success" | "failed";
  result: ToolResult | null;
  error: string | null;
};

export type ChatResponse = {
  conversation_id: string;
  response: string;
  tool_name: string | null;
  tool_calls: string[];
  tool_result: ToolResult | null;
  tool_results: ToolResult[];
  tool_executions: ToolExecution[];
  available_tools: Array<{ name: string; description: string | null }>;
  context_turns: number;
};

export type ChatMessage = {
  id: string;
  role: "user" | "assistant" | "error";
  content: string;
  result?: ToolResult | null;
  toolName?: string | null;
};

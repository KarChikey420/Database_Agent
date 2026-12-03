export type DatabaseType = "sqlite" | "postgresql" | "mysql" | "mssql";
export type Mode = "read" | "generate" | "explorer" | "developer";
export type Scalar = string | number | boolean | null;

export const databaseNames: Record<DatabaseType, string> = {
  sqlite: "SQLite", postgresql: "PostgreSQL", mysql: "MySQL", mssql: "SQL Server",
};

export interface Connection {
  id: string;
  name: string;
  db_type: DatabaseType;
  host: string;
  port: number | null;
  database: string;
  ssl_mode: string;
  allowed_schemas: string[];
  allowed_tables: string[];
  masked_columns: string[];
  sap_business_one: boolean;
}

export interface SchemaObject { schema_name: string; name: string; kind: "table" | "view" }
export interface Catalog { version: number; schemas: string[]; databases: string[]; tables: SchemaObject[] }
export interface Table extends SchemaObject {
  columns: { name: string; type: string; nullable: boolean }[];
  primary_keys: string[];
  indexes: { name: string | null; columns: string[]; unique: boolean }[];
  description: string | null;
  definition: string | null;
}
export interface Relationship {
  source: string; target: string; source_columns: string[]; target_columns: string[];
  verified: boolean; reason: string;
}
export interface QueryResult {
  columns: string[]; rows: Scalar[][]; row_count: number; elapsed_ms: number; masked: boolean; truncated: boolean;
}
export interface Validation {
  valid: boolean; kind: "read" | "script" | "invalid"; sql: string; errors: string[]; warnings: string[];
}
export interface Answer {
  message: string; sql: string; parameters: Record<string, Scalar>; dialect: string; mode: Mode;
  assumptions: string[]; validation: Validation | null; result: QueryResult | null;
  tables: string[]; retries: number; conversation_id: string | null;
}
export interface Turn { question: string; response: Answer }
export interface Conversation { id: string; connection_id: string; title: string; created: string }
export interface QueryHistory { id: number; connection_id: string; operation: string; outcome: string;
  elapsed_ms: number | null; row_count: number | null; created: string }
export interface Optimization { original_query: string; optimized_query: string | null; explanation: string[];
  index_recommendations: string[]; trade_offs: string[] }
export interface Explanation { dialect: string; plan: QueryResult; notes: string[] }

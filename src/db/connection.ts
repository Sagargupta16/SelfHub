import { fileURLToPath } from 'node:url';
import mongoose from 'mongoose';
import dotenv from 'dotenv';
import { MemoryModel, ContextModel } from './schemas.js';

// Read .env from SelfHub's own folder only: an MCP client starts the server in the
// project that is open, and that project's .env can name another database
// quiet: stdout is the MCP JSON-RPC channel, so dotenv must not log to it
dotenv.config({ path: fileURLToPath(new URL('../../.env', import.meta.url)), quiet: true });

const DEFAULT_URI = 'mongodb://localhost:27017/selfhub';
const MONGODB_URI = process.env.MONGODB_URI || DEFAULT_URI;


export async function connectDatabase(): Promise<void> {
  if (!process.env.MONGODB_URI) {
    console.error(
      `MONGODB_URI is not set, using ${DEFAULT_URI}. Set it in the config of your MCP client, or in .env in the SelfHub folder.`
    );
  }
  try {
    await mongoose.connect(MONGODB_URI);
    // Build indexes before serving: on a new database the first search_memories
    // call would otherwise fail with "text index required for $text query"
    await Promise.all([MemoryModel.init(), ContextModel.init()]);
    console.error('✅ Connected to MongoDB');
    console.error('📍 Database:', mongoose.connection.name);
  } catch (error) {
    console.error('❌ MongoDB connection error:', error);
    throw error;
  }
}

export async function shutdown(): Promise<never> {
  await mongoose.connection.close();
  console.error('🔌 MongoDB connection closed');
  process.exit(0);
}

// Graceful shutdown
process.on('SIGINT', shutdown);

export { mongoose };

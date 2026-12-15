# Modern AI Systems & Agentic Architecture

## 1. Perception & Ingestion
- Multi-modal Encoders
  > "Vision, audio, and sensor streams are unified into a shared latent space." (Paper: Unified Modality 2025)
  - Vision Transformers (ViT)
  - Audio Spec Encoders
- Real-time Context Stream
  - Dynamic Sliding Window
  - Chunk Deduplication #focal

## 2. Agentic Reasoning & Planning
- Reasoning Models
  - Chain-of-Thought (CoT)
  - Tree of Thoughts (ToT)
  - Test-time Compute Scaling #critical
    > "Allocating 10x more reasoning tokens at inference time outperforms 10x parameter scale." (OpenAI / DeepMind Study)
- Tool Use & Sandbox Execution
  - Isolated Bash / Pwsh Sandbox
  - Structured Function Calling (JSON Schema)
  - Safe Rollback & Snapshot Recovery

## 3. Memory & Knowledge Layer
- Ephemeral Working Memory
  - Current Task State
  - Subagent Conversation Bus
- Grounded Knowledge Retrieval (RAG)
  - Hierarchical Indexing
    > "Chunking strategy dictates retrieval recall: parent-child document trees preserve semantic boundaries."
  - Hybrid Search (Dense Vector + BM25)
  - GraphRAG & Entity Relations
- Long-term Episodic Memory
  - Reflection & Skill Synthesis
  - Self-Correction Failure Logs

## 4. Safety, Governance & Alignment
- Guardrail Engines
  - Input Prompt Injection Firewall
  - Structured Output Schema Validation
- Sandboxing & Access Control
  - Read-only Workspace Scoping
  - Least Privilege Network Policy #focal
    > "Network egress must require explicit human-in-the-loop authorization in production environments."
- Human-in-the-Loop (HITL)
  - High-impact Action Confirmation
  - Escalation & Approval Queues

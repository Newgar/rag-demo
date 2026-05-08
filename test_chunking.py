#!/usr/bin/env python3
"""
测试不同的分块策略
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from llama_index.core.node_parser import SentenceSplitter, NodeParser
from llama_index.core import Document as LlamaDocument

def test_different_chunking_strategies():
    """测试不同的分块策略"""
    
    # 创建测试文档
    test_text = """第一部分：文档标题

这是一个测试文档，用于测试 LlamaIndex 分块功能。
文档包含多个段落，每个段落都应该被正确处理。

第二部分：主要内容

这是第二部分的内容。
作者：测试作者
发布时间：2024年1月1日

第三部分：结论

这是结论部分。
希望分块能够保持语义完整性。"""
    
    print("测试文档内容：")
    print(test_text)
    print("\n" + "="*50 + "\n")
    
    # 策略1：按段落分隔
    print("策略1：按段落分隔 (separator='\\n')")
    splitter1 = SentenceSplitter(
        chunk_size=200,
        chunk_overlap=50,
        separator="\n",
    )
    
    doc1 = LlamaDocument(text=test_text)
    nodes1 = splitter1.get_nodes_from_documents([doc1])
    
    print(f"生成 {len(nodes1)} 个块：")
    for i, node in enumerate(nodes1):
        print(f"块 {i+1}: {node.text[:100]}...")
    print()
    
    # 策略2：按句子分隔
    print("策略2：按句子分隔 (separator='。')")
    splitter2 = SentenceSplitter(
        chunk_size=200,
        chunk_overlap=50,
        separator="。",
    )
    
    doc2 = LlamaDocument(text=test_text)
    nodes2 = splitter2.get_nodes_from_documents([doc2])
    
    print(f"生成 {len(nodes2)} 个块：")
    for i, node in enumerate(nodes2):
        print(f"块 {i+1}: {node.text[:100]}...")
    print()
    
    # 策略3：使用语义分块
    print("策略3：使用语义分块 (SemanticSplitter)")
    try:
        from llama_index.core.node_parser import SemanticSplitterNodeParser
        from llama_index.embeddings.openai import OpenAIEmbedding
        
        # 使用本地嵌入模型（如果可用）
        try:
            embedding = OpenAIEmbedding(model="text-embedding-ada-002")
            splitter3 = SemanticSplitterNodeParser(
                embed_model=embedding,
                buffer_size=1,  # 比较相邻句子的相似度
                threshold=0.5,  # 相似度阈值
            )
            
            doc3 = LlamaDocument(text=test_text)
            nodes3 = splitter3.get_nodes_from_documents([doc3])
            
            print(f"生成 {len(nodes3)} 个块：")
            for i, node in enumerate(nodes3):
                print(f"块 {i+1}: {node.text[:100]}...")
        except Exception as e:
            print(f"语义分块不可用: {e}")
    except ImportError:
        print("语义分块模块不可用")
    
    print("\n" + "="*50 + "\n")
    
    # 策略4：自定义分块逻辑
    print("策略4：自定义分块逻辑（按标题和段落）")
    
    # 按标题分割
    import re
    
    # 分割文档为部分
    parts = re.split(r'(\n|^)(第[一二三]+部分：.*\n)', test_text)
    parts = [p.strip() for p in parts if p.strip()]
    
    print(f"分割为 {len(parts)} 个部分：")
    for i, part in enumerate(parts):
        print(f"部分 {i+1}: {part[:100]}...")
    
    # 对每个部分进行分块
    custom_chunks = []
    for part in parts:
        # 按段落分割
        paragraphs = part.split('\n')
        current_chunk = ""
        
        for para in paragraphs:
            if para.strip():
                if len(current_chunk) + len(para) < 200:
                    current_chunk += para + "\n"
                else:
                    if current_chunk:
                        custom_chunks.append(current_chunk.strip())
                    current_chunk = para + "\n"
        
        if current_chunk:
            custom_chunks.append(current_chunk.strip())
    
    print(f"\n自定义分块生成 {len(custom_chunks)} 个块：")
    for i, chunk in enumerate(custom_chunks):
        print(f"块 {i+1}: {chunk[:100]}...")

if __name__ == "__main__":
    test_different_chunking_strategies()
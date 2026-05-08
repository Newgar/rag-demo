import argparse

from app.rag_service import RagService

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="本地 RAG 导入与问答工具")
    parser.add_argument("--user-id", required=True, help="用户唯一标识")
    parser.add_argument("--import-file", help="导入文件路径，支持 CSV 和 Q&A DOCX")
    parser.add_argument("--query", help="查询问题文本")
    args = parser.parse_args()

    rag = RagService()
    if args.import_file:
        result = rag.import_file(user_id=args.user_id, file_path=args.import_file)
        print(
            f"✅ 导入完成 source={result.source} total={result.total} "
            f"added={result.added} skipped={result.skipped}"
        )

    if args.query:
        context = rag.retrieve_context(user_id=args.user_id, query=args.query)
        print("📄 参考片段:", context)
        print("--- 本地 LLM 回答 ---")
        for token in rag.stream_answer(question=args.query, context=context, history=[]):
            print(token, end="", flush=True)
        print("\n------------------")

    if not args.import_file and not args.query:
        print("⚠️ 未指定动作。请使用 --import-file 或 --query。")
import os

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from starlette.websockets import WebSocketDisconnect
from fastapi.responses import JSONResponse

from app.auth import get_current_user_id, get_ws_user_id
from app.rag_service import RagService
from app.schemas import CountResponse, ImportResponse, PreviewResponse
from app.session_store import SessionStore


MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {".csv", ".docx", ".pdf"}

app = FastAPI(title="RAG API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
rag_service = RagService()
session_store = SessionStore(max_turns=10)


def _get_ext(filename: str) -> str:
    _, ext = os.path.splitext(filename or "")
    return ext.lower()


@app.post("/api/v1/rag/preview", response_model=PreviewResponse)
async def preview_documents(
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user_id),
):
    """预览文件分块结果"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")

    ext = _get_ext(file.filename)
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="仅支持csv/docx")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="文件不能为空")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="文件大小超过限制")

    # 获取分块预览
    preview_items = rag_service.preview_file(user_id=user_id, filename=file.filename, content=content)
    
    return PreviewResponse(
        data={
            "source": file.filename,
            "chunks": preview_items,
            "totalChunks": len(preview_items),
            "userId": user_id,
        }
    )


@app.post("/api/v1/rag/import", response_model=ImportResponse)
async def import_documents(
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user_id),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")

    ext = _get_ext(file.filename)
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="仅支持csv/docx")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="文件不能为空")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="文件大小超过限制")

    result = rag_service.import_bytes(user_id=user_id, filename=file.filename, content=content)
    return ImportResponse(
        data={
            "source": file.filename,
            "total": result.total,
            "added": result.added,
            "skipped": result.skipped,
            "userId": user_id,
        }
    )


@app.get("/api/v1/rag/count", response_model=CountResponse)
async def get_count(user_id: str = Depends(get_current_user_id)):
    return CountResponse(data={"userId": user_id, "count": rag_service.count(user_id)})


@app.websocket("/api/v1/rag/chat")
async def chat(websocket: WebSocket):
    await websocket.accept()
    try:
        user_id = await get_ws_user_id(websocket)
    except HTTPException:
        return

    session_id = websocket.query_params.get("sessionId")
    if not session_id:
        await websocket.send_json({"type": "error", "message": "缺少sessionId"})
        await websocket.close(code=4400)
        return

    await websocket.send_json({"type": "connected", "sessionId": session_id, "userId": user_id})

    while True:
        try:
            payload = await websocket.receive_json()
        except WebSocketDisconnect:
            break
        if payload.get("type") != "user_message":
            await websocket.send_json({"type": "error", "message": "消息类型不支持"})
            continue

        message = str(payload.get("message", "")).strip()
        if not message:
            await websocket.send_json({"type": "error", "message": "message不能为空"})
            continue

        history = session_store.get_history(user_id=user_id, session_id=session_id)
        context = rag_service.retrieve_context(user_id=user_id, query=message, n_results=3)
        await websocket.send_json({"type": "retrieval", "items": context})

        answer_text = ""
        for token in rag_service.stream_answer(question=message, context=context, history=history):
            answer_text += token
            await websocket.send_json({"type": "token", "content": token})

        session_store.append_turn(
            user_id=user_id,
            session_id=session_id,
            question=message,
            answer=answer_text,
        )
        await websocket.send_json({"type": "done", "sessionId": session_id})


@app.exception_handler(Exception)
async def unhandled_exception_handler(_, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"code": "50000", "message": f"服务器异常: {exc}", "data": None},
    )

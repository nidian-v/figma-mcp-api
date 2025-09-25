#!/usr/bin/env python3
"""
Figma HTTP API Server
基于FastAPI构建的HTTP API服务，用于在其他工作流应用中接入Figma MCP功能
"""

import asyncio
import json
import os
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

# 创建FastAPI应用
app = FastAPI(
    title="Figma MCP HTTP API",
    description="基于MCP的Figma API服务，用于工作流应用集成",
    version="1.0.0"
)

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 环境变量配置
import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# Figma API配置
FIGMA_API_BASE = "https://api.figma.com/v1"
FIGMA_TOKEN = os.getenv("FIGMA_TOKEN", "figd_9Si9EbCkQHW6FHMqOlQ83ctCQc1X2wykaJGMPUcA")

# HTTP客户端
http_client = httpx.AsyncClient(
    headers={
        "X-Figma-Token": FIGMA_TOKEN,
        "Content-Type": "application/json"
    },
    timeout=30.0
)

# API认证配置
API_KEY = os.getenv("API_KEY", "figma-mcp-api-key-2024")

# 请求模型
class FigmaFileInfoRequest(BaseModel):
    file_key: str

class FigmaFileDataRequest(BaseModel):
    file_key: str
    node_id: Optional[str] = None
    depth: Optional[int] = None

class FigmaImagesRequest(BaseModel):
    file_key: str
    node_ids: List[str]
    format: str = "png"
    scale: float = 2.0

class FigmaCommentsRequest(BaseModel):
    file_key: str

class FigmaVersionsRequest(BaseModel):
    file_key: str

class FigmaUrlParseRequest(BaseModel):
    url: str

class FigmaSearchRequest(BaseModel):
    file_key: str
    query: str
    node_type: Optional[str] = None

# 认证依赖
async def verify_api_key(x_api_key: str = Header(None)):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return x_api_key

# 工具函数
def extract_file_key_from_url(url: str) -> Optional[str]:
    """从Figma URL中提取文件key"""
    try:
        if "figma.com/file/" in url:
            parts = url.split("/file/")
            if len(parts) > 1:
                return parts[1].split("/")[0]
        elif "figma.com/design/" in url:
            parts = url.split("/design/")
            if len(parts) > 1:
                return parts[1].split("/")[0]
        return None
    except Exception:
        return None

def extract_node_id_from_url(url: str) -> Optional[str]:
    """从Figma URL中提取节点ID"""
    try:
        if "node-id=" in url:
            return url.split("node-id=")[1].split("&")[0].replace("%3A", ":")
        return None
    except Exception:
        return None

def extract_document_structure(node: Dict[str, Any], max_depth: int = 3, current_depth: int = 0) -> Dict[str, Any]:
    """递归提取文档结构，限制深度避免过大的响应"""
    if current_depth >= max_depth:
        return {
            "id": node.get("id", ""),
            "name": node.get("name", ""),
            "type": node.get("type", ""),
            "truncated": True
        }
    
    result = {
        "id": node.get("id", ""),
        "name": node.get("name", ""),
        "type": node.get("type", ""),
        "visible": node.get("visible", True),
        "constraints": node.get("constraints", {}),
        "absoluteBoundingBox": node.get("absoluteBoundingBox", {}),
        "size": node.get("size", {}),
        "fills": node.get("fills", []),
        "strokes": node.get("strokes", []),
        "strokeWeight": node.get("strokeWeight", 0),
        "cornerRadius": node.get("cornerRadius", 0),
        "characters": node.get("characters", ""),
        "style": node.get("style", {}),
        "layoutMode": node.get("layoutMode", ""),
        "primaryAxisAlignItems": node.get("primaryAxisAlignItems", ""),
        "counterAxisAlignItems": node.get("counterAxisAlignItems", ""),
        "paddingLeft": node.get("paddingLeft", 0),
        "paddingRight": node.get("paddingRight", 0),
        "paddingTop": node.get("paddingTop", 0),
        "paddingBottom": node.get("paddingBottom", 0),
        "itemSpacing": node.get("itemSpacing", 0),
        "children": []
    }
    
    if "children" in node and isinstance(node["children"], list):
        for child in node["children"]:
            result["children"].append(extract_document_structure(child, max_depth, current_depth + 1))
    
    return result

# API端点
@app.get("/")
async def root():
    """根端点，返回API信息"""
    return {
        "service": "Figma MCP HTTP API",
        "version": "1.0.0",
        "status": "running",
        "endpoints": [
            "/api/figma/file-info",
            "/api/figma/file-data", 
            "/api/figma/images",
            "/api/figma/comments",
            "/api/figma/versions",
            "/api/figma/parse-url",
            "/api/figma/search-nodes"
        ],
        "authentication": "X-API-Key header required"
    }

@app.get("/health")
async def health_check():
    """健康检查端点"""
    return {"status": "healthy", "timestamp": asyncio.get_event_loop().time()}

@app.post("/api/figma/file-info")
async def get_figma_file_info(request: FigmaFileInfoRequest, api_key: str = Depends(verify_api_key)):
    """获取Figma文件的基本信息"""
    try:
        response = await http_client.get(f"{FIGMA_API_BASE}/files/{request.file_key}")
        response.raise_for_status()
        
        data = response.json()
        
        return {
            "success": True,
            "data": {
                "name": data.get("name", ""),
                "lastModified": data.get("lastModified", ""),
                "thumbnailUrl": data.get("thumbnailUrl", ""),
                "version": data.get("version", ""),
                "role": data.get("role", ""),
                "editorType": data.get("editorType", ""),
                "linkAccess": data.get("linkAccess", ""),
                "document": {
                    "id": data.get("document", {}).get("id", ""),
                    "name": data.get("document", {}).get("name", ""),
                    "type": data.get("document", {}).get("type", ""),
                    "children": len(data.get("document", {}).get("children", []))
                }
            }
        }
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=f"Figma API error: {e.response.text}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")

@app.post("/api/figma/file-data")
async def get_figma_file_data(request: FigmaFileDataRequest, api_key: str = Depends(verify_api_key)):
    """获取Figma文件的详细数据"""
    try:
        params = {}
        if request.node_id:
            params["ids"] = request.node_id
        if request.depth:
            params["depth"] = request.depth
            
        response = await http_client.get(f"{FIGMA_API_BASE}/files/{request.file_key}", params=params)
        response.raise_for_status()
        
        data = response.json()
        
        result = {
            "success": True,
            "data": {
                "name": data.get("name", ""),
                "lastModified": data.get("lastModified", ""),
                "version": data.get("version", ""),
                "document": extract_document_structure(data.get("document", {})),
                "components": data.get("components", {}),
                "componentSets": data.get("componentSets", {}),
                "styles": data.get("styles", {}),
                "schemaVersion": data.get("schemaVersion", 0)
            }
        }
        
        return result
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=f"Figma API error: {e.response.text}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")

@app.post("/api/figma/images")
async def get_figma_images(request: FigmaImagesRequest, api_key: str = Depends(verify_api_key)):
    """获取Figma节点的图片"""
    try:
        params = {
            "ids": ",".join(request.node_ids),
            "format": request.format,
            "scale": request.scale
        }
        
        response = await http_client.get(f"{FIGMA_API_BASE}/images/{request.file_key}", params=params)
        response.raise_for_status()
        
        data = response.json()
        
        return {
            "success": True,
            "data": {
                "images": data.get("images", {}),
                "status": data.get("status", 0),
                "error": data.get("error", False)
            }
        }
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=f"Figma API error: {e.response.text}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")

@app.post("/api/figma/comments")
async def get_figma_comments(request: FigmaCommentsRequest, api_key: str = Depends(verify_api_key)):
    """获取Figma文件的评论"""
    try:
        response = await http_client.get(f"{FIGMA_API_BASE}/files/{request.file_key}/comments")
        response.raise_for_status()
        
        data = response.json()
        
        return {
            "success": True,
            "data": {
                "comments": data.get("comments", []),
                "pagination": data.get("pagination", {})
            }
        }
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=f"Figma API error: {e.response.text}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")

@app.post("/api/figma/versions")
async def get_figma_versions(request: FigmaVersionsRequest, api_key: str = Depends(verify_api_key)):
    """获取Figma文件的版本历史"""
    try:
        response = await http_client.get(f"{FIGMA_API_BASE}/files/{request.file_key}/versions")
        response.raise_for_status()
        
        data = response.json()
        
        return {
            "success": True,
            "data": {
                "versions": data.get("versions", []),
                "pagination": data.get("pagination", {})
            }
        }
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=f"Figma API error: {e.response.text}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")

@app.post("/api/figma/parse-url")
async def parse_figma_url(request: FigmaUrlParseRequest, api_key: str = Depends(verify_api_key)):
    """解析Figma URL，提取文件key和节点ID"""
    try:
        file_key = extract_file_key_from_url(request.url)
        node_id = extract_node_id_from_url(request.url)
        
        if not file_key:
            raise HTTPException(status_code=400, detail="无法从URL中提取文件key")
        
        result = {
            "success": True,
            "data": {
                "url": request.url,
                "file_key": file_key,
                "node_id": node_id,
                "parsed": True
            }
        }
        
        # 如果成功解析，尝试获取文件基本信息
        if file_key:
            try:
                file_info_response = await http_client.get(f"{FIGMA_API_BASE}/files/{file_key}")
                if file_info_response.status_code == 200:
                    file_data = file_info_response.json()
                    result["data"]["file_info"] = {
                        "name": file_data.get("name", ""),
                        "lastModified": file_data.get("lastModified", ""),
                        "version": file_data.get("version", "")
                    }
            except:
                pass  # 忽略文件信息获取失败
        
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"解析URL失败: {str(e)}")

@app.post("/api/figma/search-nodes")
async def search_figma_nodes(request: FigmaSearchRequest, api_key: str = Depends(verify_api_key)):
    """在Figma文件中搜索节点"""
    try:
        # 获取文件数据
        response = await http_client.get(f"{FIGMA_API_BASE}/files/{request.file_key}")
        response.raise_for_status()
        
        data = response.json()
        
        # 搜索匹配的节点
        matches = []
        document = data.get("document", {})
        
        def search_in_node(node: Dict[str, Any], path: str = ""):
            current_path = f"{path}/{node.get('name', '')}" if path else node.get('name', '')
            
            # 检查节点名称是否匹配
            if request.query.lower() in node.get('name', '').lower():
                if not request.node_type or node.get('type', '') == request.node_type:
                    matches.append({
                        "id": node.get('id', ''),
                        "name": node.get('name', ''),
                        "type": node.get('type', ''),
                        "path": current_path,
                        "visible": node.get('visible', True)
                    })
            
            # 递归搜索子节点
            for child in node.get('children', []):
                search_in_node(child, current_path)
        
        search_in_node(document)
        
        return {
            "success": True,
            "data": {
                "query": request.query,
                "node_type": request.node_type,
                "matches": matches,
                "total_matches": len(matches)
            }
        }
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=f"Figma API error: {e.response.text}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"搜索节点失败: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    
    # 从环境变量获取配置
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    environment = os.getenv("ENVIRONMENT", "development")
    
    print("🚀 启动Figma HTTP API服务器...")
    print(f"📋 服务地址: http://{host}:{port}")
    print(f"🔑 API密钥: {API_KEY}")
    print(f"📚 API文档: http://{host}:{port}/docs")
    print(f"🌍 环境: {environment}")
    print("=" * 50)
    
    if environment == "production":
        # 生产环境使用gunicorn
        uvicorn.run(app, host=host, port=port, workers=4)
    else:
        # 开发环境
        uvicorn.run(app, host=host, port=port, reload=True)

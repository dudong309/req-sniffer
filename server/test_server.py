"""
端到端集成测试
"""
import asyncio
import httpx
import json

BASE = "http://localhost:8000"


async def test_health():
    async with httpx.AsyncClient() as c:
        r = await c.get(f"{BASE}/")
        print(f"✅ 健康检查: {r.json()}")


async def test_tencent_doc():
    async with httpx.AsyncClient() as c:
        r = await c.post(
            f"{BASE}/api/collect/sync",
            json={
                "source_type": "tencent_doc",
                "title": "汇票管理需求",
                "content": (
                    "作为财务人员，我想要录入汇票的基本信息（票号、出票日期、到期日、金额），"
                    "以便在系统中建立汇票档案。\n"
                    "验收条件：\n"
                    "- 票号格式校验（16位数字）\n"
                    "- 金额必须大于0\n"
                    "作为财务人员，我想要记录汇票的背书转让历史，以便追踪汇票流向。"
                ),
                "url": "http://test.local/doc/123",
                "metadata": {"collected_at": "2026-05-19"}
            }
        )
        print(f"✅ 腾讯文档采集: {r.status_code}")
        print(json.dumps(r.json(), ensure_ascii=False, indent=2)[:600])


async def test_axure():
    async with httpx.AsyncClient() as c:
        r = await c.post(
            f"{BASE}/api/collect/sync",
            json={
                "source_type": "mockplus_axure",
                "title": "汇票原型注释",
                "content": (
                    "【页面】汇票列表页、汇票详情页\n"
                    "【注释】\n"
                    "- 汇票列表页：展示所有汇票，支持按票号筛选\n"
                    "- 汇票详情页：展示汇票全部字段\n"
                    "- 背书转让页：表单页面，填写被背书人、转让日期"
                ),
                "url": "http://test.local/mockplus/456",
                "metadata": {"collected_at": "2026-05-19"}
            }
        )
        print(f"✅ Axure 采集: {r.status_code}")
        print(json.dumps(r.json(), ensure_ascii=False, indent=2)[:600])


async def test_knowledge_base():
    async with httpx.AsyncClient() as c:
        r = await c.get(f"{BASE}/api/knowledge-base")
        print(f"✅ 知识库查询: {r.status_code}")
        print(json.dumps(r.json(), ensure_ascii=False, indent=2)[:400])


async def main():
    print("=" * 40)
    print("需求嗅探 - 集成测试")
    print("=" * 40)
    await test_health()
    print()
    await test_tencent_doc()
    print()
    await test_axure()
    print()
    await test_knowledge_base()
    print("\n测试完成。")


if __name__ == "__main__":
    asyncio.run(main())

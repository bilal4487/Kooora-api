from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
import json
import os
import time
from threading import Thread, Event
import uvicorn
from scraper import scrape_matches, DATA_FILE, stop_event, periodic_scraper

# تهيئة تطبيق FastAPI
app = FastAPI(
    title="Kooora API",
    description="API لاستخراج بيانات مباريات كرة القدم من موقع كورة لايف.",
    version="1.0.0"
)

# متغير لتخزين آخر وقت للتحديث
last_update_time = 0

@app.on_event("startup")
async def startup_event():
    """
    تشغيل عملية الكشط الدوري في خيط منفصل عند بدء تشغيل التطبيق.
    الفاصل الزمني هو 10 دقائق (600 ثانية) كما طلب المستخدم للنشر على Render.
    """
    global last_update_time
    # تشغيل الكشط الأولي
    scrape_matches()
    last_update_time = time.time()
    
    # تشغيل الكشط الدوري في خيط منفصل
    # Render لا يدعم المهام الخلفية المعقدة بشكل مباشر، لكن يمكن استخدام خيط بسيط
    # لتحديث البيانات بشكل دوري طالما أن الخادم يعمل.
    # الفاصل الزمني 600 ثانية (10 دقائق)
    thread = Thread(target=periodic_scraper, args=(600,))
    thread.daemon = True
    thread.start()
    print("Periodic scraper started.")

@app.on_event("shutdown")
def shutdown_event():
    """
    إيقاف خيط الكشط الدوري عند إغلاق التطبيق.
    """
    stop_event.set()
    print("Periodic scraper stopped.")

@app.get("/", tags=["Root"])
async def read_root():
    """
    نقطة نهاية ترحيبية.
    """
    return {"message": "مرحباً بك في Kooora API. اذهب إلى /matches للحصول على بيانات المباريات."}

@app.get("/matches", tags=["Matches"])
async def get_matches():
    """
    جلب بيانات المباريات من ملف response.txt.
    """
    if not os.path.exists(DATA_FILE):
        # إذا لم يكن الملف موجودًا، حاول الكشط مرة واحدة
        scrape_matches()
        if not os.path.exists(DATA_FILE):
            raise HTTPException(status_code=503, detail="Data not available. Scraper failed to fetch data.")
            
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # إضافة معلومات حول آخر تحديث
        global last_update_time
        return JSONResponse(content={
            "last_updated": time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(last_update_time)),
            "matches": data
        })
        
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="Error decoding JSON data.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {e}")

if __name__ == "__main__":
    # تشغيل التطبيق باستخدام uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), reload=True)

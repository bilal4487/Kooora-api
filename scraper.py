import requests
from bs4 import BeautifulSoup
import json
import time
import os
import re
from threading import Thread, Event

# متغير عالمي لتخزين بيانات المباريات
MATCHES_DATA = []
# اسم الملف الذي سيتم حفظ البيانات فيه
DATA_FILE = "response.txt"
# الرابط المستهدف
URL = "https://www.kora-live.im/matches-today-2/"
# الحد الأدنى للفاصل الزمني بين الطلبات (900ms)
MIN_REQUEST_INTERVAL = 0.9

# مؤشر لوقف حلقة التحديث
stop_event = Event()

def get_m3u8_link(match_url):
    """
    محاولة استخراج رابط m3u8 من صفحة البث المباشر للمباراة.
    هذه العملية قد تكون معقدة وتعتمد على بنية الصفحة الداخلية.
    سنقوم بمحاولة بسيطة للبحث عن رابط m3u8 في كود الصفحة.
    """
    try:
        # تأخير بسيط لتجنب الحظر
        time.sleep(MIN_REQUEST_INTERVAL)
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(match_url, headers=headers, timeout=10)
        response.raise_for_status()
        
        # البحث عن رابط m3u8 باستخدام تعبير نمطي
        m3u8_match = re.search(r'["\'](http[^"\']*\.m3u8[^"\']*)["\']', response.text)
        if m3u8_match:
            return m3u8_match.group(1)
        
        # محاولة أخرى للبحث عن iframe أو مصدر فيديو
        soup = BeautifulSoup(response.content, 'html.parser')
        iframe = soup.find('iframe', src=True)
        if iframe and 'm3u8' in iframe['src']:
            return iframe['src']
            
    except requests.exceptions.RequestException as e:
        print(f"Error fetching m3u8 link for {match_url}: {e}")
    except Exception as e:
        print(f"An unexpected error occurred while processing {match_url}: {e}")
        
    return ""

def scrape_matches():
    """
    إرسال طلب HTTP وتحليل الصفحة لاستخراج بيانات المباريات.
    """
    global MATCHES_DATA
    
    start_time = time.time()
    
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(URL, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        matches = soup.find_all('div', class_='AY_Match')
        
        new_matches_data = []
        
        for i, match in enumerate(matches):
            match_data = {}
            
            # 1. ID
            match_data['id'] = str(i + 1)
            
            # 2. أسماء الفرق (n1 و n2)
            n1_tag = match.select_one('.MT_Team.TM1 .TM_Name')
            n2_tag = match.select_one('.MT_Team.TM2 .TM_Name')
            match_data['n1'] = n1_tag.text.strip() if n1_tag else "غير معروف"
            match_data['n2'] = n2_tag.text.strip() if n2_tag else "غير معروف"
            
            # 3. شعارات الفرق (imag1 و imag2)
            imag1_tag = match.select_one('.MT_Team.TM1 .TM_Logo img')
            imag2_tag = match.select_one('.MT_Team.TM2 .TM_Logo img')
            match_data['imag1'] = imag1_tag.get('data-src') if imag1_tag and imag1_tag.get('data-src') else imag1_tag.get('src') if imag1_tag else ""
            match_data['imag2'] = imag2_tag.get('data-src') if imag2_tag and imag2_tag.get('data-src') else imag2_tag.get('src') if imag2_tag else ""
            
            # 4. توقيت المباراة (time)
            time_tag = match.select_one('.MT_Data .MT_Time')
            match_data['time'] = time_tag.text.strip() if time_tag else ""
            
            # 5. حالة المباراة (rt)
            rt_tag = match.select_one('.MT_Data .MT_Stat')
            match_data['rt'] = rt_tag.text.strip() if rt_tag else ""
            
            # 6. اسم القناة الناقلة (anat)
            # القناة هي العنصر الأول في قائمة MT_Info
            anat_tag = match.select_one('.MT_Info ul li:nth-child(1)')
            # إزالة رمز الميكروفون "🎤"
            channel_text = anat_tag.text.strip() if anat_tag else "غير معروف"
            match_data['anat'] = channel_text.replace('🎤', '').strip()
            
            # 7. اسم البطولة (daw)
            # البطولة هي العنصر الثالث في قائمة MT_Info
            daw_tag = match.select_one('.MT_Info ul li:nth-child(3)')
            # إزالة رمز الكأس "🏆"
            daw_text = daw_tag.text.strip() if daw_tag else "غير معروف"
            match_data['daw'] = daw_text.replace('🏆', '').strip()
            
            # 8. رابط البث المباشر (m3u8)
            # رابط صفحة البث المباشر موجود في وسم 'a' الذي يغلف المباراة
            match_link_tag = match.find('a', href=True)
            match_link = match_link_tag['href'] if match_link_tag else ""
            
            # محاولة استخراج رابط m3u8 من صفحة البث (ملاحظة: هذه خطوة قد تفشل بسبب تعقيد الموقع)
            # سنقوم بتعطيل هذه الخطوة حاليًا لتجنب التأخير الكبير والحظر، ويمكن تفعيلها لاحقًا
            # match_data['m3u8'] = get_m3u8_link(match_link) if match_link else ""
            match_data['m3u8'] = "" # تركها فارغة مؤقتاً
            
            # إضافة حالة المباراة (PM/AM) - غير متوفرة بشكل مباشر، يمكن استنتاجها من التوقيت
            match_data['ma'] = "PM" if "PM" in match_data['time'] else "AM" if "AM" in match_data['time'] else ""
            match_data['time'] = match_data['time'].replace("PM", "").replace("AM", "").strip()
            
            new_matches_data.append(match_data)
            
        MATCHES_DATA = new_matches_data
        
        # حفظ البيانات في ملف response.txt
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(MATCHES_DATA, f, ensure_ascii=False, indent=2)
            
        print(f"Successfully scraped {len(MATCHES_DATA)} matches and saved to {DATA_FILE}")
        
    except requests.exceptions.RequestException as e:
        print(f"Error during scraping: {e}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        
    end_time = time.time()
    elapsed_time = end_time - start_time
    
    # ضمان فاصل زمني لا يقل عن 900ms
    sleep_time = MIN_REQUEST_INTERVAL - elapsed_time
    if sleep_time > 0:
        time.sleep(sleep_time)

def periodic_scraper(interval_seconds):
    """
    تشغيل عملية الكشط بشكل دوري.
    """
    while not stop_event.is_set():
        scrape_matches()
        # الانتظار للفاصل الزمني المطلوب (10 دقائق للنشر على Render)
        stop_event.wait(interval_seconds)

# تهيئة البيانات عند بدء التشغيل
scrape_matches()

if __name__ == "__main__":
    # تشغيل عملية الكشط الدورية في خيط منفصل
    # سنستخدم هذا فقط للتجربة المحلية، أما على Render فسنعتمد على إعدادات النشر
    # scraper_thread = Thread(target=periodic_scraper, args=(600,)) # 10 minutes
    # scraper_thread.start()
    
    # طباعة البيانات التي تم استخراجها للتحقق
    print(json.dumps(MATCHES_DATA, ensure_ascii=False, indent=2))
    
    # يمكنك إضافة كود لتشغيل API هنا
    # ...
    pass

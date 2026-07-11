import os, sys, traceback
os.makedirs('static/agreements', exist_ok=True)
try:
    from services.pdf_service import PdfService
    url = PdfService.generate_agreement(
        chat_id='test-1234-abcd-5678',
        chat={'work_date': '2025-08-01', 'work_time_slot': 'morning', 'agreed_pay': 500},
        post={'title': 'Test Job', 'description': 'Clean the house', 'task_type': 'cleaning',
              'post_category': 'paid', 'area_name': 'Anna Nagar', 'district': 'Chennai'},
        poster={'name': 'Ravi Kumar'},
        worker={'name': 'Suresh M'},
    )
    path = url.lstrip('/')
    print('PDF URL:', url)
    print('File exists:', os.path.exists(path))
    print('File size:', os.path.getsize(path) if os.path.exists(path) else 'MISSING')
except Exception as e:
    print('ERROR:', e)
    traceback.print_exc()

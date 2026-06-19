from app import app
from io import BytesIO

with app.test_client() as client:
    with client.session_transaction() as sess:
        sess['user_id'] = 3
        sess['username'] = 'test_user'

    large_text = 'Project Xylophone is a top-secret initiative. ' * 100
    print('Text length:', len(large_text))
    
    data = {
        'file': (BytesIO(large_text.encode('utf-8')), 'test_project.txt'),
        'conversation_id': 'test_conv_999'
    }
    
    res = client.post('/api/upload', data=data, content_type='multipart/form-data')
    print('Upload response:', res.json)

"""Test GPU monitoring for both VMs."""
import httpx
import json

# VM configurations
VMS = [
    {
        'name': 'VM1 (Embeddings)',
        'url': 'http://172.21.29.2:11434',
        'api_key': None
    },
    {
        'name': 'VM2 (Vision/LLMVerse)',
        'url': 'https://172.21.29.3:11443',
        'api_key': 'ATJ-OLLAMA-0d28d0acdf159a00b22ed8b28ffef456-wE4HtBADSkZhJSGa-PROD-2026'
    },
]

def get_ollama_status(vm):
    """Get Ollama status including running models."""
    headers = {}
    if vm['api_key']:
        headers['Authorization'] = f"Bearer {vm['api_key']}"
    
    result = {
        'name': vm['name'],
        'url': vm['url'],
        'online': False,
        'models': [],
        'version': None,
    }
    
    try:
        # Get version
        r = httpx.get(f"{vm['url']}/api/version", headers=headers, verify=False, timeout=10)
        if r.status_code == 200:
            result['version'] = r.json().get('version')
            result['online'] = True
        
        # Get running models (shows memory usage)
        r = httpx.get(f"{vm['url']}/api/ps", headers=headers, verify=False, timeout=10)
        if r.status_code == 200:
            data = r.json()
            for m in data.get('models', []):
                model_info = {
                    'name': m.get('name'),
                    'size_gb': m.get('size', 0) / (1024**3),
                    'size_vram_gb': m.get('size_vram', 0) / (1024**3) if 'size_vram' in m else None,
                    'digest': m.get('digest', '')[:12],
                }
                result['models'].append(model_info)
        
        # Get available models
        r = httpx.get(f"{vm['url']}/api/tags", headers=headers, verify=False, timeout=10)
        if r.status_code == 200:
            data = r.json()
            result['available_models'] = [m.get('name') for m in data.get('models', [])]
            
    except Exception as e:
        result['error'] = str(e)
    
    return result


if __name__ == '__main__':
    print("=" * 60)
    print("GPU/Ollama Status for Both VMs")
    print("=" * 60)
    
    for vm in VMS:
        print()
        status = get_ollama_status(vm)
        print(f"📍 {status['name']}")
        print(f"   URL: {status['url']}")
        print(f"   Online: {'✓' if status['online'] else '✗'}")
        
        if status.get('version'):
            print(f"   Version: {status['version']}")
        
        if status.get('error'):
            print(f"   Error: {status['error']}")
        
        if status.get('models'):
            print(f"   Running Models:")
            for m in status['models']:
                vram = f", VRAM: {m['size_vram_gb']:.1f} GB" if m['size_vram_gb'] else ""
                print(f"     - {m['name']}: {m['size_gb']:.1f} GB{vram}")
        else:
            print(f"   Running Models: None")
        
        if status.get('available_models'):
            print(f"   Available Models: {len(status['available_models'])}")
    
    print()
    print("=" * 60)


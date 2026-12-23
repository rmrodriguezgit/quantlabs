"""Authenticated adapter to the isolated LAYA observer. No broad tools delegated."""
import requests
from flask import Blueprint, request, jsonify
from api.auth import require_auth, rate_limit
from config import settings
bp=Blueprint('observer',__name__)
@bp.route('/status',methods=['GET'])
@bp.route('/jobs',methods=['GET','POST'])
@require_auth({'admin'})
@rate_limit(60)
def observer():
    tail=request.path.rsplit('/',1)[-1]
    cookie=request.headers.get('Cookie','')
    if not cookie and request.headers.get('Authorization','').startswith('Bearer '):
        cookie=settings.cookie_name+'='+request.headers['Authorization'][7:]
    try:
        result=requests.request(request.method,'https://quantlabs.site/observer-api/'+tail,headers={'Cookie':cookie,'Origin':'https://quantlabs.site'},json=request.get_json(silent=True) if request.method=='POST' else None,timeout=50,allow_redirects=False)
        return jsonify(result.json()),result.status_code
    except Exception:
        return jsonify({'error':'observer_unavailable'}),503

"""Crea o recupera la distribución del origen Caddy del equipo, desde AWS Academy."""
import hashlib
import re
import sys
import boto3

def configurar(origen):
    if not re.fullmatch(r'[a-zA-Z0-9.-]+\.sslip\.io', origen):
        raise ValueError('Indica el nombre sslip.io de Caddy, sin protocolo ni ruta')
    cf = boto3.client('cloudfront')
    referencia = 'andesatiende-eft-' + hashlib.sha256(origen.encode()).hexdigest()[:16]
    for page in cf.get_paginator('list_distributions').paginate():
        for dist in page['DistributionList'].get('Items', []):
            origins = dist['Origins']['Items']
            if any(o['DomainName'] == origen for o in origins):
                print(f"Distribución existente: https://{dist['DomainName']} ({dist['Status']}). Revisa sus políticas.")
                return
    def politica(tipo, nombre):
        method = getattr(cf, 'list_' + tipo + '_policies')
        field = 'CachePolicy' if tipo == 'cache' else 'OriginRequestPolicy'
        items = method(Type='managed')[field + 'List']['Items']
        return next(i[field]['Id'] for i in items if i[field][field + 'Config']['Name'] in (nombre, 'Managed-' + nombre))
    methods = ['GET','HEAD','OPTIONS','PUT','POST','PATCH','DELETE']
    conf = {
        'CallerReference': referencia, 'Comment':'AndesAtiende EFT Grupo 5', 'Enabled':True,
        'Origins':{'Quantity':1,'Items':[{'Id':'caddy','DomainName':origen,'CustomOriginConfig':{
            'HTTPPort':80,'HTTPSPort':443,'OriginProtocolPolicy':'https-only',
            'OriginSslProtocols':{'Quantity':1,'Items':['TLSv1.2']}}}]},
        'DefaultCacheBehavior':{'TargetOriginId':'caddy','ViewerProtocolPolicy':'redirect-to-https',
            'AllowedMethods':{'Quantity':7,'Items':methods},'Compress':True,
            'CachePolicyId':politica('cache','CachingDisabled'),
            'OriginRequestPolicyId':politica('origin_request','AllViewerExceptHostHeader')},
        'ViewerCertificate':{'CloudFrontDefaultCertificate':True},
    }
    dist=cf.create_distribution(DistributionConfig=conf)['Distribution']
    print(f"https://{dist['DomainName']} · {dist['Id']} · {dist['Status']}")

if __name__ == '__main__':
    configurar(sys.argv[1])

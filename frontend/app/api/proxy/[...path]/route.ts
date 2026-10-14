import { NextRequest, NextResponse } from 'next/server';
const allowed = new Set(['auth/register','auth/login','auth/logout','account/usage','account/keys','account/requests','v1/models','v1/chat/completions','reseller/subaccounts','reseller/report']);
async function proxy(req: NextRequest, context: {params: Promise<{path: string[]}>}) {
  const path = (await context.params).path.join('/');
  if (!allowed.has(path) && !/^account\/keys\/[a-f0-9-]{36}$/.test(path) && !/^reseller\/subaccounts\/[a-f0-9-]{36}(\/keys)?$/.test(path)) return NextResponse.json({detail:'Rota não autorizada'},{status:404});
  const origin = req.headers.get('origin');
  const expectedOrigin = process.env.FRONTEND_ORIGIN || (process.env.NODE_ENV === 'production' ? null : 'http://127.0.0.1:3000');
  if (req.method !== 'GET' && (!expectedOrigin || origin !== expectedOrigin)) return NextResponse.json({detail:'Origem inválida'},{status:403});
  const headers: Record<string,string> = {'Content-Type':'application/json'};
  const session = req.cookies.get('ia_session')?.value;
  if (session) headers.Authorization = 'Bearer '+session;
  const idem = req.headers.get('idempotency-key');
  if (idem) headers['Idempotency-Key'] = idem;
  let body: string | undefined;
  if (req.method !== 'GET' && req.method !== 'DELETE') {
    body = await req.text();
    if (Buffer.byteLength(body) > 32768) return NextResponse.json({detail:'Corpo excede limite'},{status:413});
  }
  try {
    const upstream = await fetch((process.env.BACKEND_URL || 'http://127.0.0.1:8000')+'/'+path, {
      method:req.method,headers,body,cache:'no-store',redirect:'error',signal:AbortSignal.timeout(40000)
    });
    if (upstream.status === 204) {
      const result = new NextResponse(null,{status:204});
      if (path === 'auth/logout') result.cookies.delete('ia_session');
      return result;
    }
    const data = await upstream.json();
    if (path === 'auth/login' && upstream.ok) {
      const result = NextResponse.json({message:'Login realizado'});
      result.cookies.set('ia_session',data.access_token,{httpOnly:true,secure:process.env.NODE_ENV==='production',sameSite:'strict',path:'/',maxAge:data.expires_in});
      return result;
    }
    return NextResponse.json(data,{status:upstream.status,headers:{'Cache-Control':'no-store'}});
  } catch {return NextResponse.json({detail:'Backend indisponível ou solicitação com resultado incerto. Consulte o histórico antes de tentar novamente.'},{status:502});}
}
export {proxy as GET,proxy as POST,proxy as DELETE,proxy as PATCH};

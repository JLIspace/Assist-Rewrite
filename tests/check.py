"""Offline smoke tests. Real HTTP, simulated HA conversation interfaces."""
import asyncio, json, pathlib, sys
from types import SimpleNamespace as N
from dataclasses import dataclass
from aiohttp import web, ClientSession
from aiohttp.test_utils import TestServer

root=pathlib.Path(__file__).resolve().parents[1]/'custom_components'/'assist_rewrite'
for f in root.glob('*.py'): compile(f.read_text(),str(f),'exec')
for f in root.rglob('*.json'): json.loads(f.read_text())
@dataclass
class Input:
    text:str='Wie hoch ist der Eiffurturm?'
    agent_id:str='wrapper'
    language:str='de'
    conversation_id:str='1'
    satellite_id:str='tech'
class Speech:
    def __init__(self,language):pass
    def async_set_speech(self,text): self.text=text
class Log:
    conversation_id='1'
    def __init__(self):
        self.items=[]
        self.delta_listener=lambda log,d:self.items.append(d)
    async def async_add_delta_content_stream(self,entity,stream):
        async for part in stream:
            self.delta_listener(self,part)
            if part.get('content'): received.set()
        if self.items: yield self.items

async def native(i):
    assert i.satellite_id=='tech'
    if mode in ('live','query'):
        assert i.text=='Aktuelles Wetter.'
        invoked.append(i)
        log.delta_listener(log,{'content':'native'})
        return N(response=N(as_dict=lambda:dict(response_type='query_answer',
            speech={'plain':{'speech':'Live-Antwort von Home Assistant'}},data={})),conversation_id='1')
    if mode=='multi':
        invoked.append(i.text)
        err=len(invoked)==2 and code
        msg='Kein Ziel' if err else 'Geschaltet'
        r=Speech('de')
        r.as_dict=lambda:dict(response_type='error' if err else 'action_done',
            speech={'plain':{'speech':msg}},data=dict(code=err or ''))
        return N(response=r)
    assert i.text==rewrite
    invoked.append(i)
    log.delta_listener(log,{'content':'native'})
    return N(response=N(as_dict=lambda:dict(response_type='error' if code else 'action_done',
             speech={'plain':{'speech':'native'}},data=dict(code=code))),conversation_id='1')
sys.modules.update({'fake':N(__spec__=None,__path__=[str(root)]),'fake.vocabulary':N(vocabulary=lambda h:('FictionalVocabularySentinel',1),speaker_room=lambda h,u:'FixtureSatelliteArea',area_names=lambda h:{'küche','wohnzimmer'},entity_aliases=lambda h:{}),'homeassistant':N(),'homeassistant.components':N(conversation=N(HOME_ASSISTANT_AGENT='native',ConversationEntity=object,ConversationEntityFeature=N(CONTROL=1),ConversationResult=N,async_get_agent=lambda *a:N(async_process=native))),'homeassistant.helpers':N(intent=N(IntentResponse=Speech,IntentResponseType=N(QUERY_ANSWER='query_answer'))),'homeassistant.helpers.aiohttp_client':N(async_get_clientsession=lambda _:session)})
from fake.conversation import RewriteAgent
from fake.trace import recent, display

async def server(request):
    body=await request.json()
    calls.append(body)
    def full(text):
        return web.json_response({'choices':[{'finish_reason':'stop','message':{'content':text}}]})
    if mode=='warm':
        assert body["max_tokens"]==1 and body["cache_prompt"] and not body["stream"]
        assert body["messages"][1]["content"]=="."
        return full("ignored")
    if len(calls)==1:
        assert not body['stream']
        return full(rewrite)
    assert 'FictionalVocabularySentinel' not in str(body) and 'tools' not in body
    assert body['messages'][1]['content']==Input.text
    if not body['stream'] or mode=='json':return full('Antwort.')
    if mode=='bad':return web.Response(status=500)
    response=web.StreamResponse(headers={'Content-Type':'text/event-stream; charset=utf-8'})
    await response.prepare(request)
    async def send(obj):
        data=('data: '+json.dumps(obj,ensure_ascii=False)+'\r\n\r\n').encode()
        point=data.find(b'\xc3')+1
        await response.write(data[:point])
        await response.write(data[point:])
    parts=['UN','KL','AR.'] if mode=='unknown' else ['Bäume sind Pflanzen.',' Sie wachsen.']
    for j,p in enumerate(parts):
        await send({'choices':[{'delta':{'content':p}}]})
        if mode=='gate' and j==0:
            await asyncio.wait_for(received.wait(),2)
            assert log.items[-1]['content']==p
            gate.set()
            await asyncio.sleep(.05)
    if mode=='drop':return response
    await send({'choices':[{'delta':{},'finish_reason':'length' if mode=='limit' else 'stop'}]})
    await send({'choices':[],'usage':{'completion_tokens':11},'timings':{'predicted_per_second':11.32}})
    await response.write(b'data: [DONE]\n\n')
    return response

async def run():
    global session,log,calls,invoked,received,gate,mode,code,rewrite
    app=web.Application()
    app.router.add_post('/chat/completions',server)
    async with TestServer(app) as srv, ClientSession() as session:
        for mode in ('gate','native','unknown','bad','limit','drop','json','disabled','preview','missing','failure','no_match','unk_native','off','live','live_preview','query'):
            log=Log()
            received,gate=asyncio.Event(),asyncio.Event()
            calls,invoked=[],[]
            rewrite=('ABFRAGE: Aktuelles Wetter.' if mode=='query' else
                     'WISSEN' if mode not in ('native','missing','failure','no_match','unk_native') else 'Test')
            code={'missing':'no_valid_targets','failure':'failed_to_handle','no_match':'no_intent_match','unk_native':'no_intent_match'}.get(mode,'')
            a=RewriteAgent(N(entry_id='id',data=dict(url=str(srv.make_url('/')),model='m',key='k'),options=dict(preview=mode in ('preview','live_preview'),fallback=mode!='off',streaming=mode!='disabled',missing_target=True)))
            a.hass=1
            a.entity_id='conversation.assist_rewrite'
            custom_options={**a._entry.options,"rewrite_tokens":144,"answer_tokens":192}
            rewrite_body,_=a.request_body("Fiktiver Befehl",custom_options)
            fallback_body,_=a.request_body("Fiktive Frage",custom_options,fallback=True)
            assert rewrite_body["max_tokens"]==144 and fallback_body["max_tokens"]==192
            rules=rewrite_body["messages"][0]["content"]
            assert "STEUERUNG:" in rules and "ABFRAGE:" in rules and "WISSEN" in rules
            if mode=='unk_native': mode='no_match'
            request_input=Input(text='Aktuelles Wetter.') if mode in ('live','live_preview') else Input()
            out=await a._async_handle_message(request_input,log)
            row=recent[0]
            assert row["Rewrite Tokenlimit"]==64
            assert row["_rewrite_messages"] == tuple(
                (m["role"], m["content"]) for m in calls[0]["messages"])
            assert "FictionalVocabularySentinel" in display() and "[user]" in display()
            assert row['Rewrite-Kategorie']==('WISSEN' if rewrite=='WISSEN' else 'ABFRAGE' if mode=='query' else 'STEUERUNG')
            assert len(invoked)==int(rewrite!='WISSEN' or mode=='live')
            assert len(calls)==(1 if mode in ('native','failure','preview','off','missing','no_match','live','live_preview','query') else 2)
            if mode in ('live','query'):
                assert log.items==[{'content':'native'}]
                assert out.response.as_dict()['speech']['plain']['speech']=='Live-Antwort von Home Assistant'
                assert recent[0]['Quelle']=='Home Assistant'
                assert recent[0]['HA-Eingabe']=='Aktuelles Wetter.'
                assert recent[0]['Fallback']=='nicht aufgerufen'
                assert len(calls)==1
                assert recent[0]['Rewrite-Kategorie']==('WISSEN' if mode=='live' else 'ABFRAGE')
            if mode=='live_preview':
                assert not invoked and len(calls)==1 and not log.items
                assert recent[0]['Quelle']=='Vorschau'
                assert out.response.text=='Vorschau. Live-Abfrage an Home Assistant: Aktuelles Wetter.'
            if mode=='gate':
                assert '### Fallback' in display() and '### Rewrite' in display()
                assert '**Prompt-Tokens:**' in display() and '**LLM-Antwort**' in display()
                assert gate.is_set() and row['Antworttokens']==11 and row['Generierung t/s (Server)']==11.32
                print('First HA text before second HTTP chunk verified')
            if mode in ('unknown','bad','preview','off','live_preview'):assert not log.items
            elif mode in ('native','failure','missing','no_match','live','query'):assert log.items==[{'content':'native'}]
            elif mode=='disabled':assert not log.items and out.response.text=='Antwort.'
            else:
                assert ''.join(p.get('content','') for p in log.items)==out.response.text
                assert 'native' not in out.response.text
                if mode=='drop':assert 'unterbrochen' in out.response.text
                if mode=='limit':assert 'gekürzt' in out.response.text
            assert log.delta_listener
        mode='control'
        rewrite='WISSEN'
        calls,invoked=[],[]
        a._entry.options.update(preview=False,fallback=True)
        out=await a._async_handle_message(Input(text='Es Zimmerlampe dreißig Prozent.'),log)
        assert len(calls)==1 and not invoked
        assert out.response.text=='Bitte formuliere den Befehl noch einmal.'
        assert recent[0]['Fallback']=='nicht aufgerufen'
        assert "Standort des Sprachgeräts: FixtureSatelliteArea" in display()
        mode='multi'
        a._entry.options.update(fallback=True,preview=False)
        for rewrite,text,code,n in [
            ('Licht einschalten; Kaffeemaschine einschalten','Licht und Kaffeemaschine einschalten','','2'),
            ('Licht in Küche und Wohnzimmer ausschalten.','Licht in Küche und Wohnzimmer ausschalten.','','2'),
            ('Licht an; Kaffeemaschine an; Panel an','Licht und Kaffeemaschine und Panel an','no_intent_match','2'),
            ('Licht aus; Kaffeemaschine einschalten','Licht aus und Kaffeemaschine einschalten','','2'),
            ('Licht an; Panel an','Licht und Kaffeemaschine an','','0'),
            ('Licht an; Licht an','Licht und Licht an','','0'),
            ('Licht aus','Nicht aus','','0'),
            ('UNKLAR','Unsinn','','0'),
            ('WISSEN','Licht und Kaffeemaschine einschalten','','0')]:
            calls,invoked=[],[]
            out=await a._async_handle_message(Input(text=text),log)
            assert len(calls)==1 and len(invoked)==int(n), (text,invoked)
            if code:
                assert 'Kein Ziel' in out.response.text and 'übersprungen' in display()
        print('Multi, partial failure, room, negation, fallback gate OK')
        import fake.warmup as warm
        warm.DELAY=warm.RETRY=0
        mode="warm"
        calls.clear()
        before=list(recent)
        a.hass=N(async_create_background_task=lambda coro,name:asyncio.create_task(coro))
        w=a.warmup
        w.started()
        assert w.task is None
        a._entry.options.update(warmup=True,preview=False,fallback=True,words="Extra")
        await w.updated(None,a._entry)
        initial=w.task
        w.enter()
        await asyncio.sleep(0)
        assert initial.cancelled() and not calls
        w.leave()
        await w.task
        assert len(calls)==2 and "FictionalVocabularySentinel" not in str(calls[0])
        assert "FictionalVocabularySentinel" in str(calls[1]) and "Extra" in str(calls[1])
        assert list(recent)==before
        calls.clear()
        a._entry.options.update(fallback=False)
        w.configure()
        await w.task
        assert len(calls)==1 and "FictionalVocabularySentinel" in str(calls[0])
        w.configure()
        w.close()
        await asyncio.sleep(0)
        assert len(calls)==1 and w.task is None
        print("Warmup, cancellation, fallback and history OK")
    long = "Ü" * 3200 + "\n~~~\nEnde"
    for i in range(30):
        recent.appendleft({"id":i, "_rewrite_messages":(("system",long),("user","Hallo"))})
    for page in range(5):
        assert display(page).count(long + "\n[user]\nHallo") == 5
        assert "~~~~text" in display(page)
    assert len(recent)==25 and 'id: 29' in display() and 'id: 5' in display(4)
    print('16 paths and history OK')
asyncio.run(run())

"""Isolated Wayland capture/input helper. No network, keyboard, or file recording."""
import json
import os
import sys
import uuid
import base64

SERVICE='org.freedesktop.portal.Desktop'
PATH='/org/freedesktop/portal/desktop'

class Portal:
    def __init__(self):
        import dbus
        from dbus.mainloop.glib import DBusGMainLoop
        import gi
        gi.require_version('Gst','1.0')
        from gi.repository import GLib, Gst
        DBusGMainLoop(set_as_default=True)
        Gst.init(None)
        self.d,self.GLib,self.Gst=dbus,GLib,Gst
        self.bus=dbus.SessionBus(); self.obj=self.bus.get_object(SERVICE,PATH)
        self.remote=dbus.Interface(self.obj,SERVICE.replace('Desktop','RemoteDesktop'))
        self.cast=dbus.Interface(self.obj,'org.freedesktop.portal.ScreenCast')
        self.session=None; self.pipeline=None; self.fd=None
    def options(self,opts=None):
        return self.d.Dictionary(opts or {},signature='sv')
    def request(self,method,*args,**opts):
        token='noodle_'+uuid.uuid4().hex; opts['handle_token']=token
        sender=self.bus.get_unique_name()[1:].replace('.','_')
        path=f'/org/freedesktop/portal/desktop/request/{sender}/{token}'
        loop=self.GLib.MainLoop(); result=[]
        def reply(code,data):
            result.extend([code,data]); loop.quit()
        sig=self.bus.add_signal_receiver(reply,signal_name='Response',dbus_interface='org.freedesktop.portal.Request',path=path)
        def timeout(): loop.quit(); return False
        timer=self.GLib.timeout_add_seconds(60,timeout)
        try:
            actual=str(method(*args,self.options(opts),timeout=10))
            if actual!=path: raise RuntimeError('Unexpected portal request handle')
            if not result: loop.run()
            if not result:
                try: self.d.Interface(self.bus.get_object(SERVICE,path),'org.freedesktop.portal.Request').Close(timeout=2)
                except Exception: pass
                raise RuntimeError('KDE permission timed out')
            if result[0]: raise RuntimeError('KDE screen-control permission denied')
            return result[1]
        finally:
            if result: self.GLib.source_remove(timer)
            sig.remove()
    def start(self):
        d=self.d
        self.session=self.request(self.remote.CreateSession,session_handle_token='noodle_'+uuid.uuid4().hex)['session_handle']
        self.request(self.remote.SelectDevices,self.session,types=d.UInt32(2)) # pointer only
        self.request(self.cast.SelectSources,self.session,types=d.UInt32(1),multiple=d.Boolean(False),cursor_mode=d.UInt32(2))
        r=self.request(self.remote.Start,self.session,'')
        if not int(r.get('devices',0))&2 or len(r.get('streams',[]))!=1: raise RuntimeError('Select one display and grant mouse access')
        node,props=r['streams'][0]; self.node=int(node)
        logical=props.get('logical_size',props.get('size',()))
        if len(logical)!=2 or min(logical)<=0: raise RuntimeError('Portal did not provide logical display dimensions; mouse disabled')
        self.size=tuple(map(int,logical))
        self.fd=self.cast.OpenPipeWireRemote(self.session,self.options(),timeout=10).take()
        Gst=self.Gst
        # Keep only the newest frame; never save a recording.
        self.pipeline=Gst.parse_launch(f'pipewiresrc fd={self.fd} path={self.node} ! queue leaky=downstream max-size-buffers=1 max-size-bytes=0 max-size-time=0 ! videorate drop-only=true max-rate=5 ! videoconvert ! jpegenc quality=85 ! appsink name=latest max-buffers=1 drop=true sync=false')
        self.sink=self.pipeline.get_by_name('latest')
        if self.pipeline.set_state(Gst.State.PLAYING)==Gst.StateChangeReturn.FAILURE: raise RuntimeError('PipeWire pipeline failed to start')
    def frame(self):
        sample=self.sink.emit('try-pull-sample',5*self.Gst.SECOND)
        if sample is None:
            msg=self.pipeline.get_bus().pop_filtered(self.Gst.MessageType.ERROR)
            raise RuntimeError(str(msg.parse_error()[0]) if msg else 'No live frame received from PipeWire')
        b=sample.get_buffer()
        return base64.b64encode(b.extract_dup(0,b.get_size())).decode('ascii')
    def pointer(self,action,x,y):
        if action not in ('move','click') or type(x) is not int or type(y) is not int or not (0<=x<1000 and 0<=y<1000): raise ValueError('Invalid mouse action or coordinates')
        d=self.d; o=self.options()
        self.remote.NotifyPointerMotionAbsolute(self.session,o,d.UInt32(self.node),d.Double(x*self.size[0]/1000),d.Double(y*self.size[1]/1000),timeout=5)
        if action=='click':
            try: self.remote.NotifyPointerButton(self.session,o,d.Int32(272),d.UInt32(1),timeout=5)
            finally: self.remote.NotifyPointerButton(self.session,o,d.Int32(272),d.UInt32(0),timeout=5)
    def close(self):
        if self.pipeline is not None: self.pipeline.set_state(self.Gst.State.NULL)
        if self.session is not None:
            try: self.d.Interface(self.bus.get_object(SERVICE,self.session),'org.freedesktop.portal.Session').Close(timeout=2)
            except Exception: pass
        if self.fd is not None:
            try: os.close(self.fd)
            except OSError: pass

def emit(**data): print(json.dumps(data),flush=True)
def main():
    p=None
    try:
        p=Portal(); p.start(); emit(status='ready',size=p.size)
        for line in sys.stdin:
            msg=json.loads(line); action=msg.get('action')
            if action=='close': break
            if action=='frame': emit(image=p.frame())
            elif action in ('move','click'): p.pointer(action,msg['x'],msg['y']); emit(status='acted')
            else: raise ValueError('Unsupported action')
    except Exception as e: emit(error=str(e)[:500]); return 1
    finally:
        if p: p.close()
    return 0
if __name__=='__main__': raise SystemExit(main())

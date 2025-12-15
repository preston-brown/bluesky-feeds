import { Injectable, NgZone } from '@angular/core';
import { Subject, Observable, share } from 'rxjs';
import { webSocket, WebSocketSubject } from 'rxjs/webSocket'

@Injectable({
  providedIn: 'root',
})
export class WebsocketService {
  
  private socket$: WebSocketSubject<any>;

  constructor(private ngZone: NgZone) {
    this.socket$ = webSocket('ws://localhost:8001/ws')
  }

  get messages$(): Observable<any> {
    return this.socket$.pipe(share());
  }
}

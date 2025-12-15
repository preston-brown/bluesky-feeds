import { Component, inject, OnInit, signal } from '@angular/core';
import { WebsocketService } from '../../services/websocket-service'
import { DecimalPipe } from '@angular/common'

@Component({
  selector: 'app-dashboard-post-stack-component',
  imports: [DecimalPipe],
  templateUrl: './dashboard-post-stack-component.html',
  styleUrl: './dashboard-post-stack-component.css',
})
export class DashboardPostStackComponent implements OnInit {
  private websocketService = inject(WebsocketService);
  metrics = signal<any>({});

  ngOnInit(): void {
    this.websocketService.messages$.subscribe((data) => {
      this.metrics.set(data);
    });
  }

}

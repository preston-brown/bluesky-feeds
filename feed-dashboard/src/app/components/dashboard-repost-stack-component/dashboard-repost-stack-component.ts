import { Component, inject, OnInit, signal } from '@angular/core';
import { WebsocketService } from '../../services/websocket-service';
import { DecimalPipe } from '@angular/common'

@Component({
  selector: 'app-dashboard-repost-stack-component',
  imports: [DecimalPipe],
  templateUrl: './dashboard-repost-stack-component.html',
  styleUrl: './dashboard-repost-stack-component.css',
})
export class DashboardRepostStackComponent implements OnInit {
  private websocketService = inject(WebsocketService);
  metrics = signal<any>({});

  ngOnInit(): void {
    this.websocketService.messages$.subscribe((data) => {
      this.metrics.set(data);
    });
  }
}

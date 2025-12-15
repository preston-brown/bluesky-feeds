import { Component, inject, OnInit, signal } from '@angular/core';
import { WebsocketService } from '../../services/websocket-service';
import { DecimalPipe } from '@angular/common';

@Component({
  selector: 'app-dashboard-replies-component',
  imports: [DecimalPipe],
  templateUrl: './dashboard-replies-component.html',
  styleUrl: './dashboard-replies-component.css',
})
export class DashboardRepliesComponent implements OnInit {
  private websocketService = inject(WebsocketService);
  metrics = signal<any>({
    reply_tree: {},
  });

  ngOnInit(): void {
    this.websocketService.messages$.subscribe((data) => {
      this.metrics.set(data);
    });
  }
}

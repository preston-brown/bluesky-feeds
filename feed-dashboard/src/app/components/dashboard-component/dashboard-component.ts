import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { WebsocketService } from '../../services/websocket-service';
import { DurationPipe } from '../../pipes/duration-pipe';
import { DecimalPipe } from '@angular/common';
import { DashboardMessageProcessorComponent } from '../dashboard-message-processor-component/dashboard-message-processor-component';
import { DashboardRepliesComponent } from '../dashboard-replies-component/dashboard-replies-component';
import { DashboardPostStackComponent } from '../dashboard-post-stack-component/dashboard-post-stack-component';
import { DashboardRepostStackComponent } from '../dashboard-repost-stack-component/dashboard-repost-stack-component';

@Component({
  selector: 'app-dashboard-component',
  standalone: true,
  imports: [
    DurationPipe,
    DecimalPipe,
    DashboardMessageProcessorComponent,
    DashboardRepliesComponent,
    DashboardPostStackComponent,
    DashboardRepostStackComponent,
  ],
  templateUrl: './dashboard-component.html',
  styleUrls: ['./dashboard-component.css'],
})
export class DashboardComponent {
  metrics = signal<any>({
    messages_received: 0,
    queue_size: 0,
    accounts_followed: 0,
  });
  private websocketService = inject(WebsocketService);

  ngOnInit(): void {
    this.websocketService.messages$.subscribe((data) => {
      this.metrics.set(data);
    });
  }
}

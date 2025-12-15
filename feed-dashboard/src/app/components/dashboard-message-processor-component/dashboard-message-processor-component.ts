import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { WebsocketService } from '../../services/websocket-service';
import { DecimalPipe } from '@angular/common';

@Component({
  selector: 'app-dashboard-message-processor-component',
  imports: [DecimalPipe],
  templateUrl: './dashboard-message-processor-component.html',
  styleUrl: './dashboard-message-processor-component.css',
})
export class DashboardMessageProcessorComponent implements OnInit {
  private websocketService = inject(WebsocketService);
  metrics = signal<any>({
    message_processor: {
      out_of_lexicon_count: 0,
      op_actions: {},
      collections: {},
    },
  });

  opActionsArray = computed(() =>
    Object.entries(this.metrics().message_processor.op_actions || {})
      .map(([action, count]) => ({ action, count: Number(count) }))
      .sort((a, b) => a.action.localeCompare(b.action))
  );

  collectionsArray = computed(() => {
    const collections = Object.entries(this.metrics().message_processor.collections || {})
      .map(([collection_type, count]) => ({ collection_type, count: Number(count) }))
      .sort((a, b) => b.count - a.count);
    const top10 = collections.slice(0, 10);
    top10.sort((a, b) => a.collection_type.localeCompare(b.collection_type));
    const otherCount = collections.slice(10).reduce((sum, item) => sum + item.count, 0);
    if (otherCount > 0) {
      top10.push({ collection_type: 'other', count: otherCount });
    }
    return top10;
  });

  ngOnInit(): void {
    this.websocketService.messages$.subscribe((data) => {
      this.metrics.set(data);
    });
  }
}

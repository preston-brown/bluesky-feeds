import { ComponentFixture, TestBed } from '@angular/core/testing';

import { DashboardRepliesComponent } from './dashboard-replies-component';

describe('DashboardRepliesComponent', () => {
  let component: DashboardRepliesComponent;
  let fixture: ComponentFixture<DashboardRepliesComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [DashboardRepliesComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(DashboardRepliesComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});

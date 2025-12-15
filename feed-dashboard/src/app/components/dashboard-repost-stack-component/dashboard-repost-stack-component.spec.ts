import { ComponentFixture, TestBed } from '@angular/core/testing';

import { DashboardRepostStackComponent } from './dashboard-repost-stack-component';

describe('DashboardRepostStackComponent', () => {
  let component: DashboardRepostStackComponent;
  let fixture: ComponentFixture<DashboardRepostStackComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [DashboardRepostStackComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(DashboardRepostStackComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});

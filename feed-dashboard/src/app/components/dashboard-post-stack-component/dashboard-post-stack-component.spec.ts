import { ComponentFixture, TestBed } from '@angular/core/testing';

import { DashboardPostStackComponent } from './dashboard-post-stack-component';

describe('DashboardPostStackComponent', () => {
  let component: DashboardPostStackComponent;
  let fixture: ComponentFixture<DashboardPostStackComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [DashboardPostStackComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(DashboardPostStackComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});

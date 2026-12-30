import { Component, ChangeDetectionStrategy } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Router } from '@angular/router';
import { NgbAlert } from '@ng-bootstrap/ng-bootstrap';
import { AuthService } from '../../service/auth-service';
import { paths } from '../../paths';

@Component({
  selector: 'app-sign-out',
  imports: [NgbAlert],
  changeDetection: ChangeDetectionStrategy.Eager,
  templateUrl: './sign-out.html'
})
export class SignOut {
  errorMessage: string | null = null;

  constructor(private http: HttpClient, private authService: AuthService, private router: Router) {
    let path = paths.auth.signOut;
    this.http.get(path, {responseType: 'text'})
      .subscribe({
        next: (message: string) => {
          this.authService.fetchAuthStatus().subscribe({
            next: () => {
              setTimeout(() => {
                this.router.navigate(['/auth/sign-in']);
              }, 1000);    
            },
            error: (err: HttpErrorResponse) => {

            }
          });
        },
        error: (err: HttpErrorResponse) => {
          this.errorMessage = err.error;
        }
      });
  }
}

function [x, resnorm, F, flag] = lsqnonlin (fun, x, ~, ~, ~)
  % Levenberg-Marquardt with the documented defaults of MATLAB's lsqnonlin:
  % initial damping 0.01 (x10 / :10), 400 iterations, 200*n evaluations,
  % FunctionTolerance = StepTolerance = 1e-6, forward differences sqrt(eps).
  % With SPLICE_SOLVER=octave the solver of the Octave optim package is used.
  if strcmp (getenv ("SPLICE_SOLVER"), "octave")
    pkg load optim
    o = optimset ("MaxIter", 400);
    [x, F, cvg] = nonlin_residmin (fun, x, o);
    resnorm = sum (F(:).^2); flag = cvg; return
  end
  x = x(:); n = numel (x); lambda = 0.01; nev = 1; flag = 0;
  F = fun (x); F = F(:);
  if any (! isfinite (F))
    error ("lsqnonlin: objective function returns undefined values (%g) at the initial point", F(1));
  end
  F0 = F(1);
  J = jac (fun, x, F); nev += n; g0 = max (norm (J' * F, Inf), sqrt (eps));
  for it = 1:400
    if norm (J' * F, Inf) < 1e-10 * g0, flag = 1; break, end
    s = [J; sqrt(lambda) * eye(n)] \ [-F; zeros(n, 1)];
    Fn = fun (x + s); Fn = Fn(:); nev++;
    old = F' * F;
    if all (isfinite (Fn)) && Fn' * Fn < old
      x += s; F = Fn; lambda /= 10;
      if abs (F' * F - old) <= 1e-6 * old, flag = 3; break, end
      if norm (s) < 1e-6 * (sqrt (eps) + norm (x)), flag = 4; break, end
      J = jac (fun, x, F); nev += n;
    else
      lambda *= 10;
      if norm (s) < 1e-6 * (sqrt (eps) + norm (x)), flag = 4; break, end
    end
    if nev > 200 * n, break, end
  end
  resnorm = F' * F;
  printf ("lsqnonlin: iterations %d, evaluations %d, exit flag %d, cost %g -> %g\n", it, nev, flag, F0, F(1));
end

function J = jac (fun, x, F)
  J = zeros (numel (F), numel (x));
  for k = 1:numel (x)
    h = sqrt (eps) * max (abs (x(k)), 1);
    y = x; y(k) += h;
    J(:, k) = (fun (y)(:) - F) / h;
  end
end

--!strict

-- Wraps a per-frame callback in a named MicroProfiler scope (Ctrl+F6 /
-- LibMP), so each system shows up by name instead of as "$Script".
-- debug.profilebegin / profileend cost almost nothing when the profiler is off.
return function<T...>(name: string, callback: (T...) -> ()): (T...) -> ()
	return function(...: T...)
		debug.profilebegin(name)
		callback(...)
		debug.profileend()
	end
end

#!/usr/bin/env bash
target="*.txt"
count=0
match(){
	local dir=$1
	local count=$(find "$dir" -maxdepth 1 -type f -name "$target" | wc -l)
	echo "this directory has $count files match $target"
}
dir=${1:-.}
match "$dir" 

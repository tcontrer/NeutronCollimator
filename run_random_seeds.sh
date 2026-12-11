# Runs with a random seed for each event

NUMJOBS=1000

for i in $(seq 1 $NUMJOBS); do
    SEED1=$RANDOM SEED2=$RANDOM ./NeutronColl run2.mac
    mv ../textgen_output.txt ../textgen_jobs/textgen_output_job_$i.txt
done

#for i in $(seq 1 $NUMJOBS); do
#    python3 sort_textgen_output.py --input textgen_jobs/textgen_output_job_$i.txt
#    mv sorted_textgen_output.txt sorted_textgen_jobs/textgen_output_job_$i.txt
#done